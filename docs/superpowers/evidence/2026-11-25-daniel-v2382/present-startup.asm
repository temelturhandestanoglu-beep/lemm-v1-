
/workspace/scratch/e10ddb10c52d/recovery-assets/fixtures/neuralhub_host.dll:     file format pei-x86-64


Disassembly of section .text:

000000018005f965 <.text+0x5e965>:
   18005f965:	cmp    BYTE PTR [rip+0xe875e4],0x0        # 0x180ee6f50
   18005f96c:	jne    0x18005f977
   18005f96e:	test   BYTE PTR [rip+0xe8741c],0x1        # 0x180ee6d91
   18005f975:	je     0x18005f985
   18005f977:	cmp    BYTE PTR [rip+0xe876d2],0x0        # 0x180ee7050
   18005f97e:	je     0x18005f99f
   18005f980:	jmp    0x18005fc69
   18005f985:	test   BYTE PTR [rip+0xea6740],0x1        # 0x180f060cc
   18005f98c:	je     0x18005fc69
   18005f992:	test   BYTE PTR [rip+0xe876b7],0x1        # 0x180ee7050
   18005f999:	jne    0x18005fc69
   18005f99f:	mov    eax,DWORD PTR [r13+0x38]
   18005f9a3:	cmp    rax,0x3
   18005f9a7:	ja     0x18005fc69
   18005f9ad:	lea    rcx,[rip+0xe88fb4]        # 0x180ee8968
   18005f9b4:	mov    rax,QWORD PTR [rcx+rax*8+0xfd40]
   18005f9bc:	test   rax,rax
   18005f9bf:	je     0x18005fc69
   18005f9c5:	call   QWORD PTR [rax+0x10]
   18005f9c8:	cmp    DWORD PTR [rax+0x10],0x0
   18005f9cc:	je     0x18005fc69
   18005f9d2:	mov    al,0x1
   18005f9d4:	xchg   BYTE PTR [rip+0xe88d2e],al        # 0x180ee8708
   18005f9da:	test   al,0x1
   18005f9dc:	jne    0x18005fc69
   18005f9e2:	add    r13,0x30
   18005f9e6:	xorpd  xmm0,xmm0
   18005f9ea:	movapd XMMWORD PTR [rbp+0xc0],xmm0
   18005f9f2:	mov    QWORD PTR [rbp+0xd0],0x0
   18005f9fd:	mov    QWORD PTR [rbp+0xd8],0xf
   18005fa08:	movupd xmm0,XMMWORD PTR [r13+0x0]
   18005fa0e:	movapd XMMWORD PTR [rbp+0x20],xmm0
   18005fa13:	lea    rcx,[rbp+0x20]
   18005fa17:	lea    rsi,[rbp+0xc0]
   18005fa1e:	mov    rdx,rsi
   18005fa21:	call   0x180090de0
   18005fa26:	test   al,al
   18005fa28:	je     0x18005fabc
   18005fa2e:	lea    rcx,[rip+0xe2072f]        # 0x180e80164
   18005fa35:	lea    rdx,[rbp+0xc0]
   18005fa3c:	call   0x180092540
   18005fa41:	test   al,al
   18005fa43:	jne    0x18005fabc
   18005fa45:	lea    rcx,[rbp+0xc0]
   18005fa4c:	call   0x1801a64c0
   18005fa51:	test   al,al
   18005fa53:	je     0x18005fabc
   18005fa55:	lea    rcx,[rip+0xe207f0]        # 0x180e8024c
   18005fa5c:	lea    rdx,[rip+0x146f4d]        # 0x1801a69b0
   18005fa63:	lea    r8,[rbp+0xc0]
   18005fa6a:	call   0x180092810
   18005fa6f:	test   al,al
   18005fa71:	je     0x18005fabc
   18005fa73:	mov    eax,DWORD PTR [rip+0xe88bff]        # 0x180ee8678
   18005fa79:	mov    ecx,DWORD PTR [rip+0xeb7049]        # 0x180f16ac8
   18005fa7f:	mov    rdx,QWORD PTR gs:0x58
   18005fa88:	mov    rcx,QWORD PTR [rdx+rcx*8]
   18005fa8c:	cmp    eax,DWORD PTR [rcx+0x2bac]
   18005fa92:	jg     0x18005fe04
   18005fa98:	mov    bl,0x1
   18005fa9a:	cmp    BYTE PTR [rip+0xe88bd3],0x1        # 0x180ee8674
   18005faa1:	jne    0x18005fabe
   18005faa3:	lea    rdx,[rip+0xe1fa07]        # 0x180e7f4b1
   18005faaa:	lea    rcx,[rbp+0xc0]
   18005fab1:	mov    r8d,0x42
   18005fab7:	call   0x1800ff630
   18005fabc:	xor    ebx,ebx
   18005fabe:	lea    rcx,[rip+0xe875db]        # 0x180ee70a0
   18005fac5:	call   0x1801ee694
   18005faca:	test   eax,eax
   18005facc:	jne    0x18005fde6
   18005fad2:	cmp    DWORD PTR [rip+0xe87610],0x7fffffff        # 0x180ee70ec
   18005fadc:	je     0x18005fdf0
   18005fae2:	mov    BYTE PTR [rip+0xe87569],bl        # 0x180ee7051
   18005fae8:	mov    r8,QWORD PTR [rbp+0xd0]
   18005faef:	cmp    QWORD PTR [rbp+0xd8],0x10
   18005faf7:	jb     0x18005fb00
   18005faf9:	mov    rsi,QWORD PTR [rbp+0xc0]
   18005fb00:	lea    rdi,[rip+0xe87551]        # 0x180ee7058
   18005fb07:	mov    rcx,rdi
   18005fb0a:	mov    rdx,rsi
   18005fb0d:	call   0x1800ff630
   18005fb12:	mov    BYTE PTR [rip+0xe87537],0x1        # 0x180ee7050
   18005fb19:	xor    bl,0x1
   18005fb1c:	xchg   BYTE PTR [rip+0xe88b2c],bl        # 0x180ee864e
   18005fb22:	test   BYTE PTR [rip+0xe88b24],0x1        # 0x180ee864d
   18005fb29:	mov    al,0x1
   18005fb2b:	jne    0x18005fb36
   18005fb2d:	movzx  eax,BYTE PTR [rip+0xe88b1a]        # 0x180ee864e
   18005fb34:	and    al,0x1
   18005fb36:	xchg   BYTE PTR [rip+0xea5e0d],al        # 0x180f05949
   18005fb3c:	lea    rcx,[rip+0xe8755d]        # 0x180ee70a0
   18005fb43:	call   0x1801ee6c0
