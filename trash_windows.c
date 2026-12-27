// Windows' recycle bin, for trash.blood. In C, because Windows asks through an object with functions of ours whether a
// file may go, and only there says that it would delete the file for good.
#define WIN32_LEAN_AND_MEAN
#define COBJMACROS
#define CINTERFACE
#define INITGUID
#include <windows.h>
#include <shellapi.h>
#include <shobjidl.h>
#include <stdint.h>

// transfer source flag that Windows sets if the file will go to the recycle bin.
#define WILL_BE_RECYCLED 0x80

typedef struct {
    IFileOperationProgressSink sink;
    BOOL for_good, recycled;
    WCHAR *there;
    uint32_t room;
} Watch;

static HRESULT STDMETHODCALLTYPE query(IFileOperationProgressSink *self, REFIID kind, void **out) {
    BOOL known = IsEqualIID(kind, &IID_IUnknown) || IsEqualIID(kind, &IID_IFileOperationProgressSink);
    *out = known ? self : NULL;
    return known ? S_OK : E_NOINTERFACE;
}
// It lives as long as the call to spleen_recycle.
static ULONG STDMETHODCALLTYPE count(IFileOperationProgressSink *self) { (void)self; return 1; }
static HRESULT STDMETHODCALLTYPE nothing(IFileOperationProgressSink *self) { (void)self; return S_OK; }
static HRESULT STDMETHODCALLTYPE finished(IFileOperationProgressSink *self, HRESULT r) { (void)self, (void)r; return S_OK; }
static HRESULT STDMETHODCALLTYPE progress(IFileOperationProgressSink *self, UINT all, UINT done) { (void)self, (void)all, (void)done; return S_OK; }
// Nothing but deleting was asked for.
static HRESULT STDMETHODCALLTYPE pre_rename(IFileOperationProgressSink *s, DWORD f, IShellItem *i, LPCWSTR n) { (void)s, (void)f, (void)i, (void)n; return E_ABORT; }
static HRESULT STDMETHODCALLTYPE post_rename(IFileOperationProgressSink *s, DWORD f, IShellItem *i, LPCWSTR n, HRESULT r, IShellItem *o) { (void)s, (void)f, (void)i, (void)n, (void)r, (void)o; return S_OK; }
static HRESULT STDMETHODCALLTYPE pre_move(IFileOperationProgressSink *s, DWORD f, IShellItem *i, IShellItem *to, LPCWSTR n) { (void)s, (void)f, (void)i, (void)to, (void)n; return E_ABORT; }
static HRESULT STDMETHODCALLTYPE post_move(IFileOperationProgressSink *s, DWORD f, IShellItem *i, IShellItem *to, LPCWSTR n, HRESULT r, IShellItem *o) { (void)s, (void)f, (void)i, (void)to, (void)n, (void)r, (void)o; return S_OK; }
static HRESULT STDMETHODCALLTYPE pre_new(IFileOperationProgressSink *s, DWORD f, IShellItem *to, LPCWSTR n) { (void)s, (void)f, (void)to, (void)n; return E_ABORT; }
static HRESULT STDMETHODCALLTYPE post_new(IFileOperationProgressSink *s, DWORD f, IShellItem *to, LPCWSTR n, LPCWSTR t, DWORD a, HRESULT r, IShellItem *o) { (void)s, (void)f, (void)to, (void)n, (void)t, (void)a, (void)r, (void)o; return S_OK; }

static HRESULT STDMETHODCALLTYPE pre_delete(IFileOperationProgressSink *self, DWORD flags, IShellItem *item) {
    (void)item;
    if (flags & WILL_BE_RECYCLED) return S_OK;
    ((Watch *)self)->for_good = TRUE;
    return E_ABORT;
}
static HRESULT STDMETHODCALLTYPE post_delete(IFileOperationProgressSink *self, DWORD flags, IShellItem *item, HRESULT result, IShellItem *in_bin) {
    (void)flags, (void)item;
    Watch *watch = (Watch *)self;
    if (FAILED(result) || !in_bin) return S_OK;
    watch->recycled = TRUE;
    LPWSTR there = NULL;
    if (SUCCEEDED(IShellItem_GetDisplayName(in_bin, SIGDN_FILESYSPATH, &there)) && (uint32_t)lstrlenW(there) < watch->room) lstrcpyW(watch->there, there);
    CoTaskMemFree(there);
    return S_OK;
}

static IFileOperationProgressSinkVtbl functions = {
    query, count, count, nothing, finished, pre_rename, post_rename, pre_move, post_move, pre_move, post_move,
    pre_delete, post_delete, pre_new, post_new, progress, nothing, nothing, nothing,
};

// Writes to `there`, which has room for `room` characters, where the file is now.
int32_t spleen_recycle(const uint16_t *path, uint16_t *there, uint32_t room) {
    there[0] = 0;
    // Reading a file that only a cloud service has would download it.
    DWORD attributes = GetFileAttributesW((LPCWSTR)path);
    if (attributes == INVALID_FILE_ATTRIBUTES || attributes & (FILE_ATTRIBUTE_DIRECTORY | 0x441000)) return 2;
    HRESULT started = CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    if (FAILED(started)) return 2;
    Watch watch = {{&functions}, FALSE, FALSE, (WCHAR *)there, room};
    IFileOperation *work = NULL;
    IShellItem *item = NULL;
    HRESULT r = CoCreateInstance(&CLSID_FileOperation, NULL, CLSCTX_ALL, &IID_IFileOperation, (void **)&work);
    if (SUCCEEDED(r)) r = IFileOperation_SetOperationFlags(work, FOF_ALLOWUNDO | FOFX_RECYCLEONDELETE | FOFX_EARLYFAILURE | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI | FOF_NO_CONNECTED_ELEMENTS);
    if (SUCCEEDED(r)) r = SHCreateItemFromParsingName((LPCWSTR)path, NULL, &IID_IShellItem, (void **)&item);
    if (SUCCEEDED(r)) r = IFileOperation_DeleteItem(work, item, &watch.sink);
    if (SUCCEEDED(r)) IFileOperation_PerformOperations(work);
    if (item) IShellItem_Release(item);
    if (work) IFileOperation_Release(work);
    CoUninitialize();
    return watch.recycled ? 0 : watch.for_good ? 1 : 2;
}

static BOOL number(HKEY root, LPCWSTR key, LPCWSTR name, DWORD *out) {
    DWORD size = sizeof *out;
    return RegGetValueW(root, key, name, RRF_RT_REG_DWORD, NULL, out, &size) == ERROR_SUCCESS;
}

int32_t spleen_bin_room(const uint16_t *folder, uint64_t *used, uint64_t *most) {
    static const WCHAR policies[] = L"Software\\Microsoft\\Windows\\CurrentVersion\\Policies\\Explorer";
    WCHAR root[MAX_PATH], volume[64], key[160];
    // Network drives have no volume of their own here, and no recycle bin.
    if (!GetVolumePathNameW((LPCWSTR)folder, root, MAX_PATH) || !GetVolumeNameForVolumeMountPointW(root, volume, 64)) return 1;
    DWORD value, percent = 100;
    HKEY hives[] = {HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE};
    for (int i = 0; i < 2; i++) {
        if (number(hives[i], policies, L"NoRecycleFiles", &value) && value) return 1;
        if (number(hives[i], policies, L"RecycleBinSize", &value) && value < percent) percent = value;
    }
    // This also makes Windows note the size for a disk that it has not seen before.
    SHQUERYRBINFO info = {sizeof info};
    if (FAILED(SHQueryRecycleBinW(root, &info))) return 2;
    // "\\?\Volume{...}\" becomes "{...}".
    lstrcpyW(key, L"Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\BitBucket\\Volume\\");
    lstrcpynW(key + lstrlenW(key), volume + 10, 39);
    if (number(HKEY_CURRENT_USER, key, L"NukeOnDelete", &value) && value) return 1;
    if (!number(HKEY_CURRENT_USER, key, L"MaxCapacity", &value)) return 2;
    ULARGE_INTEGER size;
    if (!GetDiskFreeSpaceExW(root, NULL, &size, NULL)) return 2;
    uint64_t allowed = size.QuadPart / 100 * percent;
    *used = (uint64_t)info.i64Size;
    *most = (uint64_t)value << 20;
    if (*most > allowed) *most = allowed;
    return 0;
}
