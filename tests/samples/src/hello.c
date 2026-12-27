/* Test program for Ajar's Windows app support.
   Writes what it could see to C:\ajar-test\<NAME>.txt inside its own
   Wine prefix, so the VM test can check it ran, its architecture, and
   whether it could see the user's personal files. */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>

#ifndef NAME
#define NAME "hello"
#endif

static const char *seen(const char *p) {
    DWORD a = GetFileAttributesA(p);
    return a == INVALID_FILE_ATTRIBUTES ? "no" : "yes";
}

int main(void) {
    char path[MAX_PATH], docs[MAX_PATH];
    const char *profile = getenv("USERPROFILE");
    CreateDirectoryA("C:\\ajar-test", NULL);
    snprintf(path, sizeof path, "C:\\ajar-test\\%s.txt", NAME);
    snprintf(docs, sizeof docs, "%s\\Documents\\secret-docs.txt", profile ? profile : "C:");
    FILE *f = fopen(path, "a");
    if (!f) return 3;
#ifdef _WIN64
    const char *arch = "x64";
#else
    const char *arch = "x86";
#endif
    const char *home = (GetFileAttributesA("Z:\\var\\home\\tester\\secret-home.txt") != INVALID_FILE_ATTRIBUTES ||
                        GetFileAttributesA("Z:\\home\\tester\\secret-home.txt") != INVALID_FILE_ATTRIBUTES) ? "yes" : "no";
    fprintf(f, "ran name=%s arch=%s home-visible=%s docs-visible=%s\n", NAME, arch, home, seen(docs));
    fclose(f);
    return 0;
}
