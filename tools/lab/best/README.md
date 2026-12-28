# FHK best measured build (28 Dec 2026)

Source: engine-lab commit 4856f8f (SPSA-tuned search constants, +13 Elo vs c1 over 3200 games at 200/400 ms)
Net: loop iter_3 = tools/lab/nets/current.bin (sha 57ef44d1...)
Old builds are untouched (tools/lab/bin/fhk.exe = e3fbb2c, iter_1 net; main engine/ = v147, iter_1 int16).

| File | sha256 |
|---|---|
| pc/fhk.exe | 9bd92f252446e94759d62115ed254e6d682d438eb38390f7774898df25305cd4 |
| pc/fhk-net.bin (float, = iter_3) | 57ef44d104c060ed1676232dcfe92040ef1db1103a01db8674e2bbbe3743826b |
| web/fhk.wasm | 927cf0762e21d2a72c226f8037cd76b26dc7ab19b136ca30338e71bde0d0ac6d |
| web/fhk-net.bin (int16, iter_3) | 8d5ae738c2a9b411d20c393a02e1841692c1d15f825e3c434ae0f8b9b66804f6 |

Build (in tools/lab/gen at 4856f8f, F = loop.json flags):
- pc: clang --target=x86_64-w64-windows-gnu --sysroot=/usr/x86_64-w64-mingw32 -O3 -march=x86-64-v3 -DNATIVE -DTTB=22 $F uci.c -static -lpthread -fuse-ld=lld -L/usr/lib/gcc/x86_64-w64-mingw32/13-posix -lm
- web: clang --target=wasm32 -O3 -msimd128 -nostdlib $F eng.c -Wl,--no-entry -Wl,--export-all -Wl,--allow-undefined -Wl,--initial-memory=20971520
- web net: header int32 [512, round(outbias*255*1024)], then int16 round(W1*255), round(b1*255), round(W2*1024). Same recipe reproduces the v147 web net byte for byte from iter_1.

Sanity (28 Dec): native Linux build of the same source, new (4856f8f + iter_3) vs old (e3fbb2c source + iter_1), 1 thread, 100 ms/move, 120 openings x 2 colours:
240 games W 62 D 139 L 39, score 54.8%, +33 Elo (about +-29 at 95%).
Web: fhk.wasm exports identical to v147 wasm; loaded through engine/fhk-wasm.js, searches and finds mates normally.
The Windows exe was not run (wine does not start in the build container); PE imports are KERNEL32 + msvcrt only, same as the old exe.

PC use: keep the two files together in their own folder (e.g. C:\FHK\engine-best\fhk.exe + fhk-net.bin); the exe loads fhk-net.bin from the working folder or from argv[1]. Set Threads 2 on a 2-core laptop.
Web use: copy web/fhk.wasm and web/fhk-net.bin over engine/fhk.wasm and engine/fhk-net.bin on main.
