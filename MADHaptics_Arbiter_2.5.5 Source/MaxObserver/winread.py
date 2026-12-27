"""Bounded external reads from our selected local Windows game process."""
import ctypes as c
from ctypes import wintypes as w

class Reader:
    def __init__(self,pid):
        if c.sizeof(c.c_void_p)!=8:
            raise RuntimeError('Run the observer with 64-bit Python.')
        k=c.WinDLL('kernel32',use_last_error=True)
        self.open=k.OpenProcess
        self.open.argtypes=[w.DWORD,w.BOOL,w.DWORD];self.open.restype=w.HANDLE
        self.rpm=k.ReadProcessMemory
        self.rpm.argtypes=[w.HANDLE,c.c_void_p,c.c_void_p,c.c_size_t,c.POINTER(c.c_size_t)]
        self.close_handle=k.CloseHandle;self.close_handle.argtypes=[w.HANDLE]
        self.h=self.open(0x410,False,pid)
        if not self.h:
            raise c.WinError(c.get_last_error())
    def read(self,p,n):
        if p<65536 or p>0x00007fffffffffff or n<1:
            return b''
        b=c.create_string_buffer(n);count=c.c_size_t()
        self.rpm(self.h,p,b,n,c.byref(count))
        return b.raw[:count.value]
    def close(self):
        if self.h:
            self.close_handle(self.h);self.h=None
