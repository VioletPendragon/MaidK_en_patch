@echo off
rem Builds hook\bin\version.dll (needs VS2022 Build Tools with x86 C++, git)
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul || exit /b 1
cd /d "%~dp0"
if not exist Detours git clone --depth 1 https://github.com/microsoft/Detours.git
if not exist Detours\lib.X86\detours.lib (pushd Detours\src & nmake /nologo & popd)
cl /nologo /O2 /MT /EHsc /LD /utf-8 /IDetours\include krkrtl.cpp /link /LIBPATH:Detours\lib.X86 /DEF:version.def /OUT:bin\version.dll
del krkrtl.obj krkrtl.exp krkrtl.lib 2>nul
