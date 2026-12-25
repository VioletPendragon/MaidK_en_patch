// KrkrTL - translation hook for KiriKiri Z (version.dll proxy)
//  tl_dump\   exists -> every file the game opens is saved here (decrypted), names logged to tl_dump\_files.log
//  tl_patch\  exists -> if tl_patch\<path> (or tl_patch\<basename>) exists, the game gets that file instead
#include <windows.h>
#include <string>
#include <vector>
#include <set>
#include "detours.h"
#pragma comment(lib, "detours.lib")

typedef unsigned __int64 tjs_uint64; typedef __int64 tjs_int64; typedef unsigned int tjs_uint; typedef int tjs_int;

// ---------------- version.dll proxy ----------------
#define VFUNCS(X) X(GetFileVersionInfoA) X(GetFileVersionInfoByHandle) X(GetFileVersionInfoExA) X(GetFileVersionInfoExW) \
 X(GetFileVersionInfoSizeA) X(GetFileVersionInfoSizeExA) X(GetFileVersionInfoSizeExW) X(GetFileVersionInfoSizeW) X(GetFileVersionInfoW) \
 X(VerFindFileA) X(VerFindFileW) X(VerInstallFileA) X(VerInstallFileW) X(VerLanguageNameA) X(VerLanguageNameW) X(VerQueryValueA) X(VerQueryValueW)
#define DECL(n) extern "C" FARPROC o_##n = nullptr; extern "C" __declspec(naked) void P_##n() { __asm { jmp [o_##n] } }
VFUNCS(DECL)
static void LoadRealVersion() {
    wchar_t p[MAX_PATH]; GetSystemDirectoryW(p, MAX_PATH); wcscat_s(p, L"\\version.dll");
    HMODULE h = LoadLibraryW(p);
#define LOADF(n) o_##n = GetProcAddress(h, #n);
    VFUNCS(LOADF)
}

// ---------------- engine types ----------------
class tTJSBinaryStream {
public:
    virtual tjs_uint64 __cdecl Seek(tjs_int64 offset, tjs_int whence) = 0;
    virtual tjs_uint __cdecl Read(void* buffer, tjs_uint read_size) = 0;
    virtual tjs_uint __cdecl Write(const void* buffer, tjs_uint write_size) = 0;
    virtual void __cdecl SetEndOfStorage() = 0;
    virtual tjs_uint64 __cdecl GetSize() = 0;
    virtual ~tTJSBinaryStream() {}
};
struct tTJSVariantString_S { tjs_int RefCount; wchar_t* LongString; wchar_t ShortString[22]; tjs_int Length; };
static const wchar_t* TStr(void* ttstr) {
    if (!ttstr) return L""; tTJSVariantString_S* v = *(tTJSVariantString_S**)ttstr; if (!v) return L"";
    return v->LongString ? v->LongString : v->ShortString;
}

class MemStream : public tTJSBinaryStream {
    std::vector<unsigned char> d; tjs_uint64 pos = 0;
public:
    MemStream(std::vector<unsigned char>&& v) : d(std::move(v)) {}
    tjs_uint64 __cdecl Seek(tjs_int64 off, tjs_int whence) override {
        tjs_int64 np = whence == 0 ? off : whence == 1 ? (tjs_int64)pos + off : (tjs_int64)d.size() + off;
        if (np < 0) np = 0; if (np > (tjs_int64)d.size()) np = d.size(); pos = np; return pos;
    }
    tjs_uint __cdecl Read(void* b, tjs_uint n) override {
        tjs_uint64 left = d.size() - pos; if (n > left) n = (tjs_uint)left;
        if (n) memcpy(b, d.data() + pos, n); pos += n; return n;
    }
    tjs_uint __cdecl Write(const void*, tjs_uint) override { return 0; }
    void __cdecl SetEndOfStorage() override {}
    tjs_uint64 __cdecl GetSize() override { return d.size(); }
};

// ---------------- state ----------------
static std::wstring g_root, g_dump, g_patch;
static bool g_doDump = false, g_doPatch = false;
static CRITICAL_SECTION g_cs;
static std::set<std::wstring> g_seen;

static void Log(const std::wstring& s) {
    std::wstring p = g_root + L"krkrtl.log";
    HANDLE h = CreateFileW(p.c_str(), FILE_APPEND_DATA, FILE_SHARE_READ, 0, OPEN_ALWAYS, 0, 0);
    if (h == INVALID_HANDLE_VALUE) return;
    int n = WideCharToMultiByte(CP_UTF8, 0, s.c_str(), (int)s.size(), 0, 0, 0, 0);
    std::string u(n, 0); WideCharToMultiByte(CP_UTF8, 0, s.c_str(), (int)s.size(), &u[0], n, 0, 0); u += "\r\n";
    DWORD w; WriteFile(h, u.data(), (DWORD)u.size(), &w, 0); CloseHandle(h);
}
static bool DirExists(const std::wstring& p) { DWORD a = GetFileAttributesW(p.c_str()); return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY); }
static bool FileExists(const std::wstring& p) { DWORD a = GetFileAttributesW(p.c_str()); return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY); }
static void MakeDirs(const std::wstring& path) { // create parent dirs of a file path
    for (size_t i = g_root.size(); i < path.size(); i++) if (path[i] == L'\\') CreateDirectoryW(path.substr(0, i).c_str(), 0);
}

// "file://./d/x/data.xp3>scenario/a.ks" -> "scenario\a.ks" ; "arc://./a.ks" -> "a.ks"
static std::wstring RelName(const std::wstring& full) {
    std::wstring s = full;
    size_t gt = s.rfind(L'>'); if (gt != std::wstring::npos) s = s.substr(gt + 1);
    else { size_t p = s.find(L"://"); if (p != std::wstring::npos) { s = s.substr(p + 3); if (s.compare(0, 2, L"./") == 0) s = s.substr(2); } }
    std::wstring o;
    for (wchar_t c : s) { if (c == L'/') c = L'\\'; if (c == L':' || c == L'*' || c == L'?' || c == L'"' || c == L'<' || c == L'|') c = L'_'; o += c; }
    while (!o.empty() && o[0] == L'\\') o.erase(0, 1);
    return o;
}
static std::wstring Lower(std::wstring s) { for (auto& c : s) c = towlower(c); return s; }
static std::wstring Ext(const std::wstring& s) { size_t d = s.rfind(L'.'), b = s.rfind(L'\\'); return (d == std::wstring::npos || (b != std::wstring::npos && d < b)) ? L"" : Lower(s.substr(d)); }
static bool IsMedia(const std::wstring& ext) {
    static const wchar_t* m[] = { L".png",L".jpg",L".jpeg",L".bmp",L".tlg",L".tlg5",L".tlg6",L".webp",L".ogg",L".opus",L".wav",L".mp3",L".mpg",L".mpeg",L".mp4",L".wmv",L".avi",L".webm",L".amv",L".psd",L".dll",L".sig",0 };
    for (int i = 0; m[i]; i++) if (ext == m[i]) return true; return false;
}
static bool ReadFileAll(const std::wstring& p, std::vector<unsigned char>& out) {
    HANDLE h = CreateFileW(p.c_str(), GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, 0, 0);
    if (h == INVALID_HANDLE_VALUE) return false;
    DWORD sz = GetFileSize(h, 0), r = 0; out.resize(sz); BOOL ok = sz == 0 || ReadFile(h, out.data(), sz, &r, 0); CloseHandle(h); return ok && r == sz;
}
static void DumpStream(tTJSBinaryStream* st, const std::wstring& rel) {
    std::wstring out = g_dump + rel;
    if (FileExists(out)) return;
    tjs_uint64 size = st->GetSize(); if (size > 64 * 1024 * 1024) return;
    std::vector<unsigned char> buf((size_t)size);
    tjs_uint64 cur = st->Seek(0, 1); st->Seek(0, 0);
    tjs_uint got = size ? st->Read(buf.data(), (tjs_uint)size) : 0; st->Seek((tjs_int64)cur, 0);
    MakeDirs(out);
    HANDLE h = CreateFileW(out.c_str(), GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0);
    if (h != INVALID_HANDLE_VALUE) { DWORD w; WriteFile(h, buf.data(), got, &w, 0); CloseHandle(h); }
}

// ---------------- hook ----------------
struct FakeStr { tjs_int RefCount; wchar_t* LongString; wchar_t ShortString[22]; tjs_int Length; DWORD HeapFlag; DWORD Hint; };
static bool g_crawled = false;
typedef tTJSBinaryStream* (__fastcall* tCreateStream2)(void* name, tjs_uint flags);
static tTJSBinaryStream* TryOpen(tCreateStream2 fn, void* name) {
    __try { return fn(name, 0); } __except (EXCEPTION_EXECUTE_HANDLER) { return nullptr; }
}
static void Crawl();

typedef tTJSBinaryStream* (__fastcall* tCreateStream)(void* name, tjs_uint flags);
static tCreateStream o_CreateStream = nullptr;

static tTJSBinaryStream* __fastcall H_CreateStream(void* name, tjs_uint flags) {
    if ((flags & 0x0f) == 0 && (g_doPatch || g_doDump)) {
        std::wstring full = TStr(name), rel = RelName(full);
        if (g_doPatch && !rel.empty()) {
            std::wstring p1 = g_patch + rel, base = rel.substr(rel.rfind(L'\\') + 1), p2 = g_patch + base, hit;
            if (FileExists(p1)) hit = p1; else if (FileExists(p2)) hit = p2;
            if (!hit.empty()) {
                std::vector<unsigned char> v;
                if (ReadFileAll(hit, v)) {
                    EnterCriticalSection(&g_cs); if (g_seen.insert(L"P" + full).second) Log(L"[patch] " + full + L" <= " + hit); LeaveCriticalSection(&g_cs);
                    return new MemStream(std::move(v));
                }
            }
        }
        tTJSBinaryStream* st = o_CreateStream(name, flags); // may throw (file not found) - nothing to clean up here
        bool realName = full.find(L'>') == std::wstring::npos && full.compare(0, 7, L"file://") != 0 && !(full.size() > 1 && full[1] == L':');
        if (g_doDump && st && !rel.empty() && realName) {
            EnterCriticalSection(&g_cs);
            if (g_seen.insert(full).second) {
                Log(L"[open] " + full);
                if (!IsMedia(Ext(rel))) DumpStream(st, rel);
            }
            LeaveCriticalSection(&g_cs);
        }
        if (g_doDump && !g_crawled && Lower(rel) == L"title.ks") { g_crawled = true; Crawl(); }
        return st;
    }
    return o_CreateStream(name, flags);
}
static void Crawl() {
    std::vector<unsigned char> v; if (!ReadFileAll(g_dump + L"_crawl.txt", v)) return;
    std::string a(v.begin(), v.end()); if (a.size() >= 3 && (BYTE)a[0] == 0xEF) a = a.substr(3);
    int n = MultiByteToWideChar(CP_UTF8, 0, a.data(), (int)a.size(), 0, 0); std::wstring w(n, 0); MultiByteToWideChar(CP_UTF8, 0, a.data(), (int)a.size(), &w[0], n);
    int ok = 0, fail = 0; std::wstring failed;
    std::vector<std::wstring> q; std::set<std::wstring> qs;
    auto push = [&](const std::wstring& n) { if (!n.empty() && qs.insert(Lower(n)).second) q.push_back(n); };
    size_t i = 0;
    while (i < w.size()) {
        size_t e = w.find(L'\n', i); if (e == std::wstring::npos) e = w.size();
        std::wstring line = w.substr(i, e - i); i = e + 1;
        while (!line.empty() && (line.back() == L'\r' || line.back() == L' ')) line.pop_back();
        push(line);
    }
    for (size_t k = 0; k < q.size(); k++) {
        std::wstring line = q[k];
        static wchar_t buf[1024]; wcsncpy_s(buf, line.c_str(), _TRUNCATE);
        static FakeStr fs; memset(&fs, 0, sizeof fs); fs.RefCount = 0x10000000; fs.LongString = buf; fs.Length = (tjs_int)wcslen(buf);
        FakeStr* pfs = &fs; void* ttstr = &pfs;
        tTJSBinaryStream* st = TryOpen(H_CreateStream, ttstr);   // goes through our hook -> dumped
        if (!st) { fail++; failed += line + L" "; continue; }
        ok++;
        if (Ext(line) == L".scn") { // follow "xxx.txt" references inside the PSB string pool
            tjs_uint64 sz = st->GetSize(); std::vector<char> d((size_t)sz + 1, 0); st->Seek(0, 0); st->Read(d.data(), (tjs_uint)sz);
            for (size_t j = 4; j + 4 < d.size(); j++) {
                if (d[j] == 0 && _strnicmp(&d[j - 4], ".txt", 4) == 0) {
                    size_t st0 = j - 4; while (st0 > 0 && d[st0 - 1] != 0) st0--;
                    std::string u(&d[st0], j - st0); if (u.size() > 200 || u.find_first_of("/\\ :*?\"<>|\n\t") != std::string::npos) continue;
                    int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, u.data(), (int)u.size(), 0, 0); if (n <= 0) continue;
                    std::wstring wn(n, 0); MultiByteToWideChar(CP_UTF8, 0, u.data(), (int)u.size(), &wn[0], n);
                    push(wn + L".scn");
                }
            }
        }
        delete st;
    }
    Log(L"[crawl] ok=" + std::to_wstring(ok) + L" fail=" + std::to_wstring(fail));
    if (!failed.empty()) Log(L"[crawl-fail] " + failed);
}

static const char SIG[] = "\x55\x8B\xEC\x6A\xFF\x68\x2A\x2A\x2A\x2A\x64\xA1\x2A\x2A\x2A\x2A\x50\x83\xEC\x5C\x53\x56\x57\xA1\x2A\x2A\x2A\x2A\x33\xC5\x50\x8D\x45\xF4\x64\xA3\x2A\x2A\x2A\x2A\x89\x65\xF0\x89\x4D\xEC\xC7\x45\x2A\x2A\x2A\x2A\x2A\xE8\x2A\x2A\x2A\x2A\x8B\x4D\xF4\x64\x89\x0D\x2A\x2A\x2A\x2A\x59\x5F\x5E\x5B\x8B\xE5\x5D\xC3";
static void* FindSig(HMODULE mod) {
    auto dos = (PIMAGE_DOS_HEADER)mod; auto nt = (PIMAGE_NT_HEADERS)((BYTE*)mod + dos->e_lfanew);
    auto sec = IMAGE_FIRST_SECTION(nt); size_t n = sizeof(SIG) - 1;
    for (int i = 0; i < nt->FileHeader.NumberOfSections; i++, sec++) {
        if (!(sec->Characteristics & IMAGE_SCN_MEM_EXECUTE)) continue;
        BYTE* b = (BYTE*)mod + sec->VirtualAddress; size_t sz = sec->Misc.VirtualSize;
        for (size_t j = 0; j + n <= sz; j++) {
            size_t k = 0; for (; k < n; k++) if ((BYTE)SIG[k] != 0x2A && b[j + k] != (BYTE)SIG[k]) break;
            if (k == n) return b + j;
        }
    }
    return nullptr;
}

static void Init(HMODULE self) {
    InitializeCriticalSection(&g_cs);
    wchar_t p[MAX_PATH]; GetModuleFileNameW(nullptr, p, MAX_PATH);
    g_root = p; g_root = g_root.substr(0, g_root.rfind(L'\\') + 1);
    g_dump = g_root + L"tl_dump\\"; g_patch = g_root + L"tl_patch\\";
    g_doDump = DirExists(g_dump); g_doPatch = DirExists(g_patch);
    Log(L"---- KrkrTL start: dump=" + std::to_wstring(g_doDump) + L" patch=" + std::to_wstring(g_doPatch));
    if (!g_doDump && !g_doPatch) return;
    o_CreateStream = (tCreateStream)FindSig(GetModuleHandleW(nullptr));
    if (!o_CreateStream) { Log(L"TVPCreateStream signature NOT found - hook disabled"); return; }
    DetourTransactionBegin(); DetourUpdateThread(GetCurrentThread());
    DetourAttach(&(PVOID&)o_CreateStream, H_CreateStream);
    LONG r = DetourTransactionCommit();
    Log(r == NO_ERROR ? L"Hooked TVPCreateStream" : L"Detour failed: " + std::to_wstring(r));
}

BOOL APIENTRY DllMain(HMODULE h, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) { DisableThreadLibraryCalls(h); LoadRealVersion(); Init(h); }
    return TRUE;
}
