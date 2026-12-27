/* Small windowed test app installed by the test .msi.  Shows a window for
   a few seconds, writes C:\ajar-test\msi-app.txt and exits. */
#include <windows.h>
#include <stdio.h>

static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == WM_PAINT) {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT r;
        GetClientRect(h, &r);
        DrawTextA(dc, "Hello from a Windows app on Ajar!", -1, &r, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        EndPaint(h, &ps);
        return 0;
    }
    if (m == WM_TIMER) { DestroyWindow(h); return 0; }
    if (m == WM_DESTROY) { PostQuitMessage(0); return 0; }
    return DefWindowProcA(h, m, w, l);
}

int WINAPI WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show) {
    WNDCLASSA wc = {0};
    wc.lpfnWndProc = proc;
    wc.hInstance = inst;
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    wc.lpszClassName = "AjarTest";
    wc.hIcon = LoadIconA(inst, MAKEINTRESOURCEA(1));
    RegisterClassA(&wc);
    HWND h = CreateWindowA("AjarTest", "Ajar Test App", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                           100, 100, 520, 260, NULL, NULL, inst, NULL);
    SetTimer(h, 1, 15000, NULL);
    MSG msg;
    while (GetMessageA(&msg, NULL, 0, 0) > 0) { TranslateMessage(&msg); DispatchMessageA(&msg); }
    CreateDirectoryA("C:\\ajar-test", NULL);
    FILE *f = fopen("C:\\ajar-test\\msi-app.txt", "a");
    if (f) { fprintf(f, "ran msi-app\n"); fclose(f); }
    return 0;
}
