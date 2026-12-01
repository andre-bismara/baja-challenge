/* BajaChallenge.exe: starts the game with the Python shipped with the installation. */
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, PWSTR cmd, int show)
{
    wchar_t dir[MAX_PATH], line[3 * MAX_PATH], exe[MAX_PATH + 40], *s;
    STARTUPINFOW si = { sizeof(si) };
    PROCESS_INFORMATION pi;
    GetModuleFileNameW(NULL, dir, MAX_PATH);
    s = wcsrchr(dir, L'\\'); if (s) *s = 0;
    swprintf(exe, MAX_PATH + 40, L"%ls\\runtime\\pythonw.exe", dir);
    swprintf(line, 3 * MAX_PATH, L"\"%ls\" -E -s -B \"%ls\\app\\main.py\"", exe, dir);
    if (!CreateProcessW(exe, line, NULL, NULL, FALSE, 0, NULL, dir, &si, &pi)) {
        MessageBoxW(NULL, L"Nao foi possivel iniciar o jogo. Reinstale o BAJA CHALLENGE.", L"BAJA CHALLENGE", MB_ICONERROR);
        return 1;
    }
    CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
    return 0;
}
