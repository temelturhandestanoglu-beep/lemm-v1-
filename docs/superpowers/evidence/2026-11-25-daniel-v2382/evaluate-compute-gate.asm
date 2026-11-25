
/workspace/scratch/e10ddb10c52d/recovery-assets/fixtures/neuralhub_host.dll:     file format pei-x86-64


Disassembly of section .text:

000000018006d379 <.text+0x6c379>:
   18006d379:	test   rdi,rdi
   18006d37c:	je     0x18006d490
   18006d382:	test   rsi,rsi
   18006d385:	je     0x18006d490
   18006d38b:	cmp    QWORD PTR [rbp+0x4c0],0x0
   18006d393:	je     0x18006d490
   18006d399:	test   r13,r13
   18006d39c:	je     0x18006d490
   18006d3a2:	cmp    QWORD PTR [rbp+0x3f0],0x0
   18006d3aa:	je     0x18006d490
   18006d3b0:	mov    eax,DWORD PTR [rip+0xe8b742]        # 0x180ef8af8
   18006d3b6:	test   eax,eax
   18006d3b8:	jle    0x18006dde2
   18006d3be:	mov    QWORD PTR [rbp+0xd8],rdx
