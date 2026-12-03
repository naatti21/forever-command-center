"""Run pinned public addon Lua files in a clean Lua 5.4 VM with test stubs."""
import ctypes as C
from ctypes.util import find_library
import sys


def run(script):
    lib = find_library('lua5.4')
    if not lib:
        raise RuntimeError('liblua5.4 is required for offline addon checks')
    vm = C.CDLL(lib)
    ptr = C.c_void_p
    vm.luaL_newstate.restype = ptr
    vm.luaL_openlibs.argtypes = [ptr]
    vm.luaL_loadstring.argtypes = [ptr, C.c_char_p]
    vm.lua_pcallk.argtypes = [ptr, C.c_int, C.c_int, C.c_int, C.c_ssize_t, ptr]
    vm.lua_tolstring.argtypes = [ptr, C.c_int, ptr]
    vm.lua_tolstring.restype = C.c_char_p
    vm.lua_close.argtypes = [ptr]
    state = vm.luaL_newstate()
    if not state:
        raise RuntimeError('Could not create Lua VM')
    try:
        vm.luaL_openlibs(state)
        status = vm.luaL_loadstring(state, script.encode()) or vm.lua_pcallk(state, 0, 0, 0, 0, None)
        if status:
            raise RuntimeError(vm.lua_tolstring(state, -1, None).decode())
    finally:
        vm.lua_close(state)


if __name__ == '__main__':
    run(sys.stdin.read())
