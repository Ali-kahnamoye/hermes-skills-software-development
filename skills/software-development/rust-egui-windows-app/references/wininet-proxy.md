# Setting and restoring the Windows system proxy from Rust (no crates)

Use when your app tunnels traffic through a local relay and must make WinINET apps (Edge/Chrome, Office,
most native apps) use it — then put the user's settings back exactly.

## Registry contract

`HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings`

| Value | Type | Meaning |
|---|---|---|
| `ProxyEnable` | REG_DWORD | 1 = on |
| `ProxyServer` | REG_SZ | `127.0.0.1:8890` (or `http=…;https=…`) |
| `ProxyOverride` | REG_SZ | bypass list, e.g. `localhost;127.*;10.*;172.*;192.168.*;<local>` |

Writing the keys alone is not enough — running apps cache the settings until WinINET is told to reload.

## FFI (edition 2021, no extra crates)

```rust
#[link(name = "advapi32")]
extern "system" {
    fn RegOpenKeyExW(hkey: isize, sub: *const u16, opt: u32, sam: u32, out: *mut isize) -> i32;
    fn RegCloseKey(key: isize) -> i32;
    fn RegQueryValueExW(key: isize, name: *const u16, rsv: *mut u32, ty: *mut u32,
                        data: *mut u8, len: *mut u32) -> i32;
    fn RegSetValueExW(key: isize, name: *const u16, rsv: u32, ty: u32,
                      data: *const u8, len: u32) -> i32;
}
#[link(name = "wininet")]
extern "system" {
    fn InternetSetOptionW(h: *mut core::ffi::c_void, opt: u32,
                          buf: *mut core::ffi::c_void, len: u32) -> i32;
}
const HKEY_CURRENT_USER: isize = 0x8000_0001u32 as isize;
const KEY_QUERY_VALUE: u32 = 0x0001; const KEY_SET_VALUE: u32 = 0x0002; const KEY_READ: u32 = 0x20019;
const REG_SZ: u32 = 1; const REG_DWORD: u32 = 4;
```

- Names and strings are UTF-16 with a trailing NUL (`OsStr::encode_wide().chain(once(0))`).
- Reading a string: query the size first, allocate, query again, take UTF-16 up to the first NUL.
- After any write: `InternetSetOptionW(null_mut(), 39, null_mut(), 0)` (SETTINGS_CHANGED), then
  `InternetSetOptionW(null_mut(), 37, null_mut(), 0)` (REFRESH). Both, in that order.
- Take `Option<&str>` for the string values so a restore can write an **empty** `ProxyServer` instead of
  leaving your relay address behind.

## Snapshot / restore discipline (this is where tools break people's internet)

1. Snapshot `(enable, server, override)` **before** the first write and persist it next to the exe
   (`state.json`) — a crash between "proxy on" and "proxy off" otherwise leaves every browser pointed at
   a dead localhost port.
2. Restore on disconnect **and** in the exit path (`atexit` / after `run_native` returns), then clear the
   snapshot.
3. Restore **unconditionally when a snapshot exists**, not only when the in-memory state says
   "connected": a previous process may have died while connected, and the new process can only know from
   the file.
4. `ProxyOverride` is part of the snapshot. Overwriting it with your bypass list and not putting it back
   is a silent settings change the user notices weeks later.
5. Read the values back after writing; a failed `RegSetValueExW` must surface as a visible error, not a
   silently "connected" UI.

## Verify from outside the process

```powershell
reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings" /v ProxyEnable
reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings" /v ProxyServer
```

And, more meaningfully, run a real request through the relay (`CONNECT host:443`, expect an `HTTP/1.`
reply): registry state alone does not prove traffic flows.
