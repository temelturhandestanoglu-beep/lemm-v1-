#pragma once
#include "windows.h"
struct MODULEINFO { void* lpBaseOfDll; DWORD SizeOfImage; void* EntryPoint; };
BOOL GetModuleInformation(HANDLE, HMODULE, MODULEINFO*, DWORD);
