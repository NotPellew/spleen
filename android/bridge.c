// Connects Blood with the app's Java classes. Everything else here is Blood calling Java by one door.
#include <android/log.h>
#include <jni.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

int32_t blood_android_register_view(uint64_t java_vm);
int32_t blood_last_trap_code(void);
const char *blood_last_trap_msg(void);
void spleen_work(uint32_t job, uint64_t number, const uint8_t *folder, size_t length);

static JavaVM *vm;
static jclass engine;
static jmethodID told, asked;
static atomic_int over;
static _Atomic uint64_t progress, asked_about;
static atomic_int learning;

// Nothing but this may be asked of Java after something went wrong there. Says whether it did.
static int failed(JNIEnv *env) {
    if (!(*env)->ExceptionCheck(env)) return 0;
    (*env)->ExceptionDescribe(env);
    (*env)->ExceptionClear(env);
    return 1;
}

// Hands a message to Engine.told. Only threads that Java started may call this.
void spleen_tell(uint32_t code, const uint8_t *data, size_t length) {
    JNIEnv *env = NULL;
    if ((*vm)->GetEnv(vm, (void **)&env, JNI_VERSION_1_6) != JNI_OK) return;
    jbyteArray bytes = (*env)->NewByteArray(env, (jsize)length);
    if (failed(env)) return;
    (*env)->SetByteArrayRegion(env, bytes, 0, (jsize)length, (const jbyte *)data);
    (*env)->CallStaticVoidMethod(env, engine, told, (jint)code, bytes);
    failed(env);
    (*env)->DeleteLocalRef(env, bytes);
}

// Asks Engine.asked something. Returns the length of the answer in out, or -1 if there is none.
static int64_t ask(JNIEnv *env, uint32_t question, const uint8_t *about, size_t length, uint8_t *out, size_t room) {
    jbyteArray bytes = (*env)->NewByteArray(env, (jsize)length);
    if (failed(env)) return -1;
    (*env)->SetByteArrayRegion(env, bytes, 0, (jsize)length, (const jbyte *)about);
    jbyteArray answer = (*env)->CallStaticObjectMethod(env, engine, asked, (jint)question, bytes);
    int has_failed = failed(env);
    (*env)->DeleteLocalRef(env, bytes);
    if (has_failed || !answer) return -1;
    size_t size = (size_t)(*env)->GetArrayLength(env, answer);
    if (size <= room) (*env)->GetByteArrayRegion(env, answer, 0, (jsize)size, (jbyte *)out);
    (*env)->DeleteLocalRef(env, answer);
    return size <= room ? (int64_t)size : -1;
}

// The same from any thread. Java gets to know Blood's own ones only for as long as this takes.
int64_t spleen_ask(uint32_t question, const uint8_t *about, size_t length, uint8_t *out, size_t room) {
    JNIEnv *env = NULL;
    if ((*vm)->GetEnv(vm, (void **)&env, JNI_VERSION_1_6) == JNI_OK) return ask(env, question, about, length, out, room);
    if ((*vm)->AttachCurrentThread(vm, &env, NULL) != JNI_OK) return -1;
    int64_t answer = ask(env, question, about, length, out, room);
    (*vm)->DetachCurrentThread(vm);
    return answer;
}

// Whether the running scan shall end, asked by its threads and set by Java.
int32_t spleen_is_over(void) { return atomic_load(&over); }

// How far a scan is, from its threads to the one that looks at it.
void spleen_reached(uint32_t done, uint32_t all) { atomic_store(&progress, (uint64_t)done << 32 | all); }
uint64_t spleen_progress(void) { return atomic_load(&progress); }

// What Android asks its person about, and whether Spleen is about to learn from the answer, for whoever looks meanwhile.
void spleen_ask_about(uint64_t note) { atomic_store(&asked_about, note); }
uint64_t spleen_asked_about(void) { return atomic_load(&asked_about); }
void spleen_will_learn(void) { atomic_store(&learning, 1); }
int32_t spleen_is_learning(void) { return atomic_load(&learning); }

static void end(JNIEnv *env, jclass class, jboolean now) {
    (void)env, (void)class;
    atomic_store(&over, now);
}

// Java's way in. If Blood gives up in the middle of a job, the person hears about it.
static void work(JNIEnv *env, jclass class, jint job, jlong number, jbyteArray folder) {
    (void)class;
    jbyte *name = (*env)->GetByteArrayElements(env, folder, NULL);
    if (!name) return;
    spleen_work((uint32_t)job, (uint64_t)number, (const uint8_t *)name, (size_t)(*env)->GetArrayLength(env, folder));
    (*env)->ReleaseByteArrayElements(env, folder, name, JNI_ABORT);
    // LEARN in engine.blood, whatever came of it.
    if (job == 121) atomic_store(&learning, 0);
    if (!blood_last_trap_code()) return;
    __android_log_print(ANDROID_LOG_ERROR, "Spleen", "job %d stopped: %s", job, blood_last_trap_msg());
    // PROBLEM, and the place of Broken in TROUBLES, texts.blood.
    spleen_tell(3, (const uint8_t[]){0}, 1);
}

// Sets an environment variable, where Blood looks for its folders. Java's own setenv does not reach
// native code everywhere, for example not in the emulator.
static void set(JNIEnv *env, jclass class, jstring name, jstring value) {
    (void)class;
    const char *n = (*env)->GetStringUTFChars(env, name, NULL);
    const char *v = n ? (*env)->GetStringUTFChars(env, value, NULL) : NULL;
    if (v) setenv(n, v, 1);
    if (v) (*env)->ReleaseStringUTFChars(env, value, v);
    if (n) (*env)->ReleaseStringUTFChars(env, name, n);
}

JNIEXPORT jint JNI_OnLoad(JavaVM *java, void *reserved) {
    (void)reserved;
    JNIEnv *env = NULL;
    if ((*java)->GetEnv(java, (void **)&env, JNI_VERSION_1_6) != JNI_OK) return JNI_ERR;
    jclass found = (*env)->FindClass(env, "org/spleen/Engine");
    if (!found) return JNI_ERR;
    engine = (*env)->NewGlobalRef(env, found);
    told = (*env)->GetStaticMethodID(env, engine, "told", "(I[B)V");
    asked = (*env)->GetStaticMethodID(env, engine, "asked", "(I[B)[B");
    const JNINativeMethod methods[] = {{"work", "(IJ[B)V", work}, {"end", "(Z)V", end}, {"set", "(Ljava/lang/String;Ljava/lang/String;)V", set}};
    if (!told || !asked || (*env)->RegisterNatives(env, engine, methods, 3) != JNI_OK) return JNI_ERR;
    vm = java;
    return blood_android_register_view((uint64_t)(uintptr_t)java);
}
