// Connects Blood with the app's Java classes. Everything else here is Blood calling Java by one door.
#include <android/log.h>
#include <jni.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

int32_t blood_android_register_view(uint64_t java_vm);
int32_t blood_last_trap_code(void);
const char *blood_last_trap_msg(void);
void spleen_work(uint32_t job, uint64_t number, const uint8_t *folder, size_t length);

static JavaVM *vm;
static jclass engine;
static jmethodID told;
static atomic_int over;

// Hands a message to Engine.told. Only threads that Java started may call this.
void spleen_tell(uint32_t code, const uint8_t *data, size_t length) {
    JNIEnv *env = NULL;
    if ((*vm)->GetEnv(vm, (void **)&env, JNI_VERSION_1_6) != JNI_OK) return;
    jbyteArray bytes = (*env)->NewByteArray(env, (jsize)length);
    if (!bytes) return;
    (*env)->SetByteArrayRegion(env, bytes, 0, (jsize)length, (const jbyte *)data);
    (*env)->CallStaticVoidMethod(env, engine, told, (jint)code, bytes);
    (*env)->DeleteLocalRef(env, bytes);
}

// Whether the running scan shall end, asked by its threads and set by Java.
int32_t spleen_is_over(void) { return atomic_load(&over); }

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
    if (!blood_last_trap_code()) return;
    __android_log_print(ANDROID_LOG_ERROR, "Spleen", "job %d stopped: %s", job, blood_last_trap_msg());
    const char *problem = "Something went wrong inside Spleen. Close it and open it again.";
    spleen_tell(3, (const uint8_t *)problem, strlen(problem));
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
    const JNINativeMethod methods[] = {{"work", "(IJ[B)V", work}, {"end", "(Z)V", end}, {"set", "(Ljava/lang/String;Ljava/lang/String;)V", set}};
    if (!told || (*env)->RegisterNatives(env, engine, methods, 3) != JNI_OK) return JNI_ERR;
    vm = java;
    return blood_android_register_view((uint64_t)(uintptr_t)java);
}
