
/workspace/scratch/e10ddb10c52d/recovery-assets/fixtures/neuralhub_host.dll:     file format pei-x86-64


Disassembly of section .text:

000000018006c250 <.text+0x6b250>:
   18006c250:	push   rbp
   18006c251:	push   rsi
   18006c252:	push   rdi
   18006c253:	push   rbx
   18006c254:	sub    rsp,0x48
   18006c258:	lea    rbp,[rsp+0x40]
   18006c25d:	mov    QWORD PTR [rbp+0x0],0xfffffffffffffffe
   18006c265:	cmp    BYTE PTR [rip+0xe7ade4],0x1        # 0x180ee7050
   18006c26c:	jne    0x18006c2b1
   18006c26e:	test   rcx,rcx
   18006c271:	sete   al
   18006c274:	lea    rdx,[rip+0xe7acd5]        # 0x180ee6f50
   18006c27b:	add    rdx,0x108
   18006c282:	cmp    rcx,rdx
   18006c285:	sete   dl
   18006c288:	or     dl,al
   18006c28a:	jne    0x18006c38a
   18006c290:	mov    r8,QWORD PTR [rip+0xe7add1]        # 0x180ee7068
   18006c297:	cmp    QWORD PTR [rip+0xe7add1],0x10        # 0x180ee7070
   18006c29f:	jb     0x18006c37e
   18006c2a5:	mov    rdx,QWORD PTR [rip+0xe7adac]        # 0x180ee7058
   18006c2ac:	jmp    0x18006c385
   18006c2b1:	cmp    DWORD PTR [rip+0xe7adc0],0x0        # 0x180ee7078
   18006c2b8:	jns    0x18006c426
   18006c2be:	mov    rbx,rcx
   18006c2c1:	xorps  xmm0,xmm0
   18006c2c4:	movaps XMMWORD PTR [rbp-0x20],xmm0
   18006c2c8:	mov    QWORD PTR [rbp-0x10],0x0
   18006c2d0:	mov    QWORD PTR [rbp-0x8],0xf
   18006c2d8:	lea    rdi,[rbp-0x20]
   18006c2dc:	mov    rcx,rdi
   18006c2df:	call   0x1801a5af0
   18006c2e4:	movzx  eax,al
   18006c2e7:	mov    DWORD PTR [rip+0xe7ad8b],eax        # 0x180ee7078
   18006c2ed:	mov    r8,QWORD PTR [rbp-0x10]
   18006c2f1:	cmp    QWORD PTR [rbp-0x8],0x10
   18006c2f6:	jb     0x18006c2fc
   18006c2f8:	mov    rdi,QWORD PTR [rbp-0x20]
   18006c2fc:	lea    rsi,[rip+0xe7ad7d]        # 0x180ee7080
   18006c303:	mov    rcx,rsi
   18006c306:	mov    rdx,rdi
   18006c309:	call   0x1800ff630
   18006c30e:	cmp    DWORD PTR [rip+0xe7ad63],0x0        # 0x180ee7078
   18006c315:	je     0x18006c3c1
   18006c31b:	mov    eax,DWORD PTR [rip+0xe7c357]        # 0x180ee8678
   18006c321:	mov    ecx,DWORD PTR [rip+0xeaa7a1]        # 0x180f16ac8
   18006c327:	mov    rdx,QWORD PTR gs:0x58
   18006c330:	mov    rcx,QWORD PTR [rdx+rcx*8]
   18006c334:	cmp    eax,DWORD PTR [rcx+0x2bac]
   18006c33a:	jg     0x18006c4a7
   18006c340:	cmp    BYTE PTR [rip+0xe7c32d],0x1        # 0x180ee8674
   18006c347:	jne    0x18006c36c
   18006c349:	mov    DWORD PTR [rip+0xe7ad25],0x0        # 0x180ee7078
   18006c353:	lea    rcx,[rip+0xe7ad26]        # 0x180ee7080
   18006c35a:	lea    rdx,[rip+0xe13150]        # 0x180e7f4b1
   18006c361:	mov    r8d,0x42
   18006c367:	call   0x1800ff630
   18006c36c:	cmp    DWORD PTR [rip+0xe7ad05],0x0        # 0x180ee7078
   18006c373:	je     0x18006c3c1
   18006c375:	lea    rsi,[rip+0xe19d08]        # 0x180e86084
   18006c37c:	jmp    0x18006c3d2
   18006c37e:	lea    rdx,[rip+0xe7acd3]        # 0x180ee7058
   18006c385:	call   0x1800ff630
   18006c38a:	movzx  eax,BYTE PTR [rip+0xe7acc0]        # 0x180ee7051
   18006c391:	xor    al,0x1
   18006c393:	xchg   BYTE PTR [rip+0xe7c2b5],al        # 0x180ee864e
   18006c399:	test   BYTE PTR [rip+0xe7c2ad],0x1        # 0x180ee864d
   18006c3a0:	mov    al,0x1
   18006c3a2:	jne    0x18006c3ad
   18006c3a4:	movzx  eax,BYTE PTR [rip+0xe7c2a3]        # 0x180ee864e
   18006c3ab:	and    al,0x1
   18006c3ad:	xchg   BYTE PTR [rip+0xe99596],al        # 0x180f05949
   18006c3b3:	movzx  eax,BYTE PTR [rip+0xe7ac97]        # 0x180ee7051
   18006c3ba:	xor    al,0x1
   18006c3bc:	jmp    0x18006c49e
   18006c3c1:	cmp    QWORD PTR [rip+0xe7accf],0x10        # 0x180ee7098
   18006c3c9:	jb     0x18006c3d2
   18006c3cb:	mov    rsi,QWORD PTR [rip+0xe7acae]        # 0x180ee7080
   18006c3d2:	lea    rcx,[rip+0xe028eb]        # 0x180e6ecc4
   18006c3d9:	mov    rdx,rsi
   18006c3dc:	call   0x18007e810
   18006c3e1:	mov    rax,QWORD PTR [rbp-0x8]
   18006c3e5:	cmp    rax,0x10
   18006c3e9:	mov    rcx,rbx
   18006c3ec:	jb     0x18006c426
   18006c3ee:	mov    rcx,QWORD PTR [rbp-0x20]
   18006c3f2:	lea    rdx,[rax+0x1]
   18006c3f6:	cmp    rdx,0x1000
   18006c3fd:	jb     0x18006c41e
   18006c3ff:	mov    r8,QWORD PTR [rcx-0x8]
   18006c403:	add    rcx,0xfffffffffffffff8
   18006c407:	sub    rcx,r8
   18006c40a:	cmp    rcx,0x20
   18006c40e:	jae    0x18006c4d8
   18006c414:	add    rax,0x28
   18006c418:	mov    rdx,rax
   18006c41b:	mov    rcx,r8
   18006c41e:	call   0x1801f30a0
   18006c423:	mov    rcx,rbx
   18006c426:	test   rcx,rcx
   18006c429:	sete   al
   18006c42c:	lea    rdx,[rip+0xe7ab1d]        # 0x180ee6f50
   18006c433:	add    rdx,0x130
   18006c43a:	cmp    rcx,rdx
   18006c43d:	sete   dl
   18006c440:	or     dl,al
   18006c442:	jne    0x18006c46a
   18006c444:	mov    r8,QWORD PTR [rip+0xe7ac45]        # 0x180ee7090
   18006c44b:	cmp    QWORD PTR [rip+0xe7ac45],0x10        # 0x180ee7098
   18006c453:	jb     0x18006c45e
   18006c455:	mov    rdx,QWORD PTR [rip+0xe7ac24]        # 0x180ee7080
   18006c45c:	jmp    0x18006c465
   18006c45e:	lea    rdx,[rip+0xe7ac1b]        # 0x180ee7080
   18006c465:	call   0x1800ff630
   18006c46a:	cmp    DWORD PTR [rip+0xe7ac07],0x0        # 0x180ee7078
   18006c471:	sete   al
   18006c474:	xchg   BYTE PTR [rip+0xe7c1d4],al        # 0x180ee864e
   18006c47a:	test   BYTE PTR [rip+0xe7c1cc],0x1        # 0x180ee864d
   18006c481:	mov    al,0x1
   18006c483:	jne    0x18006c48e
   18006c485:	movzx  eax,BYTE PTR [rip+0xe7c1c2]        # 0x180ee864e
   18006c48c:	and    al,0x1
   18006c48e:	xchg   BYTE PTR [rip+0xe994b5],al        # 0x180f05949
   18006c494:	cmp    DWORD PTR [rip+0xe7abdd],0x0        # 0x180ee7078
   18006c49b:	sete   al
   18006c49e:	add    rsp,0x48
   18006c4a2:	pop    rbx
   18006c4a3:	pop    rdi
   18006c4a4:	pop    rsi
   18006c4a5:	pop    rbp
   18006c4a6:	ret
   18006c4a7:	lea    rcx,[rip+0xe7c1ca]        # 0x180ee8678
   18006c4ae:	call   0x1801f30d4
   18006c4b3:	cmp    DWORD PTR [rip+0xe7c1be],0xffffffff        # 0x180ee8678
   18006c4ba:	jne    0x18006c340
   18006c4c0:	mov    BYTE PTR [rip+0xe7c1ad],0x0        # 0x180ee8674
   18006c4c7:	lea    rcx,[rip+0xe7c1aa]        # 0x180ee8678
   18006c4ce:	call   0x1801f318c
   18006c4d3:	jmp    0x18006c340
   18006c4d8:	ud2
