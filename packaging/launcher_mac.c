/* BAJA CHALLENGE.app executable: runs the Python bundled in Resources. */
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(void)
{
    char path[4096], real[4096], py[4600], script[4600], *s;
    uint32_t n = sizeof(path);
    if (_NSGetExecutablePath(path, &n) || !realpath(path, real)) return 1;
    s = strrchr(real, '/'); *s = 0;          /* .../Contents/MacOS */
    s = strrchr(real, '/'); *s = 0;          /* .../Contents */
    snprintf(py, sizeof(py), "%s/Resources/runtime/bin/python3.12", real);
    snprintf(script, sizeof(script), "%s/Resources/app/main.py", real);
    execl(py, py, "-E", "-s", "-B", script, (char *)NULL);
    perror("BajaChallenge");
    return 1;
}
