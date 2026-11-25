
/workspace/scratch/e10ddb10c52d/recovery-assets/fixtures/neuralhub_host.dll:     file format pei-x86-64


Disassembly of section .text:

000000018006c7e0 <.text+0x6b7e0>:
   18006c7e0:	push   rbp
   18006c7e1:	push   r15
   18006c7e3:	push   r14
   18006c7e5:	push   r13
   18006c7e7:	push   r12
   18006c7e9:	push   rsi
   18006c7ea:	push   rdi
   18006c7eb:	push   rbx
   18006c7ec:	sub    rsp,0xa8
   18006c7f3:	lea    rbp,[rsp+0x80]
   18006c7fb:	movapd XMMWORD PTR [rbp+0x10],xmm7
   18006c800:	movapd XMMWORD PTR [rbp+0x0],xmm6
   18006c805:	mov    QWORD PTR [rbp-0x8],0xfffffffffffffffe
   18006c80d:	mov    esi,edx
   18006c80f:	mov    edi,ecx
   18006c811:	cmp    ecx,0x40
   18006c814:	setge  al
   18006c817:	cmp    edx,0x40
   18006c81a:	setge  cl
   18006c81d:	test   al,cl
   18006c81f:	jne    0x18006c837
   18006c821:	lea    rcx,[rip+0xe0a1a9]        # 0x180e769d1
   18006c828:	mov    edx,edi
   18006c82a:	mov    r8d,esi
   18006c82d:	call   0x18007e810
   18006c832:	jmp    0x18006cac3
   18006c837:	cmp    DWORD PTR [rip+0xe8c2ba],0x0        # 0x180ef8af8
   18006c83e:	jle    0x18006c891
   18006c840:	mov    rbx,r9
   18006c843:	mov    r14d,r8d
   18006c846:	call   0x1801a70d0
   18006c84b:	test   rax,rax
   18006c84e:	je     0x18006c89d
   18006c850:	cmp    DWORD PTR [rip+0xe7aaca],edi        # 0x180ee7320
   18006c856:	jne    0x18006c89d
   18006c858:	cmp    DWORD PTR [rip+0xe7aac6],esi        # 0x180ee7324
   18006c85e:	jne    0x18006c89d
   18006c860:	lea    rcx,[rip+0xe055fd]        # 0x180e71e64
   18006c867:	mov    edx,edi
   18006c869:	mov    r8d,esi
   18006c86c:	call   0x18007e810
   18006c871:	movaps xmm6,XMMWORD PTR [rbp+0x0]
   18006c875:	movaps xmm7,XMMWORD PTR [rbp+0x10]
   18006c879:	add    rsp,0xa8
   18006c880:	pop    rbx
   18006c881:	pop    rdi
   18006c882:	pop    rsi
   18006c883:	pop    r12
   18006c885:	pop    r13
   18006c887:	pop    r14
   18006c889:	pop    r15
   18006c88b:	pop    rbp
   18006c88c:	jmp    0x180055800
   18006c891:	lea    rcx,[rip+0xe0a0a6]        # 0x180e7693e
   18006c898:	jmp    0x18006cabe
   18006c89d:	call   0x1800a40f0
   18006c8a2:	test   al,al
   18006c8a4:	je     0x18006cab7
   18006c8aa:	call   0x1801d5ea0
   18006c8af:	mov    DWORD PTR [rbp-0x10],eax
   18006c8b2:	cmp    QWORD PTR [rip+0xe99476],0x0        # 0x180f05d30
   18006c8ba:	jne    0x18006c8c9
   18006c8bc:	lea    rcx,[rip+0xe9946d]        # 0x180f05d30
   18006c8c3:	call   QWORD PTR [rip+0xe314ef]        # 0x180e9ddb8
   18006c8c9:	lea    rcx,[rbp-0x30]
   18006c8cd:	call   QWORD PTR [rip+0xe314dd]        # 0x180e9ddb0
   18006c8d3:	xorps  xmm6,xmm6
   18006c8d6:	cvtsi2sd xmm6,QWORD PTR [rbp-0x30]
   18006c8dc:	xorps  xmm7,xmm7
   18006c8df:	cvtsi2sd xmm7,QWORD PTR [rip+0xe99448]        # 0x180f05d30
   18006c8e8:	xorpd  xmm0,xmm0
   18006c8ec:	movapd XMMWORD PTR [rbp-0x30],xmm0
   18006c8f1:	mov    QWORD PTR [rbp-0x20],0x0
   18006c8f9:	mov    QWORD PTR [rbp-0x18],0xf
   18006c901:	call   0x1801d38a0
   18006c906:	movzx  eax,BYTE PTR [rip+0xe7a819]        # 0x180ee7126
   18006c90d:	movzx  ecx,BYTE PTR [rip+0xe7a810]        # 0x180ee7124
   18006c914:	mov    BYTE PTR [rsp+0x30],al
   18006c918:	mov    BYTE PTR [rsp+0x20],cl
   18006c91c:	mov    BYTE PTR [rsp+0x28],0x1
   18006c921:	lea    r12,[rbp-0x30]
   18006c925:	mov    ecx,edi
   18006c927:	mov    edx,esi
   18006c929:	mov    r8d,r14d
   18006c92c:	mov    r9,r12
   18006c92f:	call   0x1801a7450
   18006c934:	mov    r15b,al
   18006c937:	call   0x1801d3bf0
   18006c93c:	mov    BYTE PTR [rbp-0x9],r15b
   18006c940:	test   r15b,r15b
   18006c943:	je     0x18006c9a1
   18006c945:	mov    eax,edi
   18006c947:	mov    r15d,esi
   18006c94a:	imul   r15,rax
   18006c94e:	shl    r15,0x4
   18006c952:	mov    rcx,QWORD PTR [rip+0xe7a9af]        # 0x180ee7308
   18006c959:	test   rcx,rcx
   18006c95c:	je     0x18006c967
   18006c95e:	cmp    QWORD PTR [rip+0xe7a9b3],r15        # 0x180ee7318
   18006c965:	jae    0x18006c995
   18006c967:	test   rcx,rcx
   18006c96a:	je     0x18006c971
   18006c96c:	call   0x1801d5170
   18006c971:	mov    QWORD PTR [rip+0xe7a9a0],r15        # 0x180ee7318
   18006c978:	lea    rdx,[rip+0xe7a989]        # 0x180ee7308
   18006c97f:	lea    r8,[rip+0xdfc9a2]        # 0x180e69328
   18006c986:	mov    rcx,r15
   18006c989:	call   0x1801d4d40
   18006c98e:	mov    QWORD PTR [rip+0xe7a97b],rax        # 0x180ee7310
   18006c995:	mov    DWORD PTR [rip+0xe7a985],edi        # 0x180ee7320
   18006c99b:	mov    DWORD PTR [rip+0xe7a983],esi        # 0x180ee7324
   18006c9a1:	call   0x1801d2a90
   18006c9a6:	test   eax,eax
   18006c9a8:	je     0x18006c9ce
   18006c9aa:	call   0x1801d5d40
   18006c9af:	cmp    rax,QWORD PTR [rip+0xe8c1e2]        # 0x180ef8b98
   18006c9b6:	je     0x18006c9ce
   18006c9b8:	mov    QWORD PTR [rip+0xe8c1d9],rax        # 0x180ef8b98
   18006c9bf:	lea    rcx,[rip+0xe1f605]        # 0x180e8bfcb
   18006c9c6:	mov    rdx,rax
   18006c9c9:	call   0x180004df0
   18006c9ce:	cmp    QWORD PTR [rbp-0x18],0x10
   18006c9d3:	jb     0x18006c9d9
   18006c9d5:	mov    r12,QWORD PTR [rbp-0x30]
   18006c9d9:	cmp    QWORD PTR [rip+0xe9934f],0x0        # 0x180f05d30
   18006c9e1:	jne    0x18006c9f0
   18006c9e3:	lea    rcx,[rip+0xe99346]        # 0x180f05d30
   18006c9ea:	call   QWORD PTR [rip+0xe313c8]        # 0x180e9ddb8
   18006c9f0:	lea    rcx,[rbp-0x38]
   18006c9f4:	call   QWORD PTR [rip+0xe313b6]        # 0x180e9ddb0
   18006c9fa:	mov    r13,QWORD PTR [rbp-0x38]
   18006c9fe:	mov    r15,QWORD PTR [rip+0xe9932b]        # 0x180f05d30
   18006ca05:	call   0x1801d5ea0
   18006ca0a:	mulsd  xmm6,QWORD PTR [rip+0x1cdb56]        # 0x18023a568
   18006ca12:	divsd  xmm6,xmm7
   18006ca16:	xorps  xmm0,xmm0
   18006ca19:	cvtsi2sd xmm0,r13
   18006ca1e:	mulsd  xmm0,QWORD PTR [rip+0x1cdb42]        # 0x18023a568
   18006ca26:	cvtsi2sd xmm1,r15
   18006ca2b:	divsd  xmm0,xmm1
   18006ca2f:	subsd  xmm0,xmm6
   18006ca33:	sub    eax,DWORD PTR [rbp-0x10]
   18006ca36:	lea    rcx,[rip+0xdf9d5c]        # 0x180e66799
   18006ca3d:	lea    rdx,[rip+0xe13c2c]        # 0x180e80670
   18006ca44:	cmp    BYTE PTR [rbp-0x9],0x0
   18006ca48:	cmovne rdx,rcx
   18006ca4c:	mov    QWORD PTR [rsp+0x40],r12
   18006ca51:	mov    DWORD PTR [rsp+0x30],eax
   18006ca55:	mov    QWORD PTR [rsp+0x28],rdx
   18006ca5a:	mov    DWORD PTR [rsp+0x20],r14d
   18006ca5f:	movsd  QWORD PTR [rsp+0x38],xmm0
   18006ca65:	lea    rcx,[rip+0xe02b17]        # 0x180e6f583
   18006ca6c:	mov    rdx,rbx
   18006ca6f:	mov    r8d,edi
   18006ca72:	mov    r9d,esi
   18006ca75:	call   0x18007e810
   18006ca7a:	mov    rax,QWORD PTR [rbp-0x18]
   18006ca7e:	cmp    rax,0x10
   18006ca82:	jb     0x18006cac3
   18006ca84:	mov    rcx,QWORD PTR [rbp-0x30]
   18006ca88:	lea    rdx,[rax+0x1]
   18006ca8c:	cmp    rdx,0x1000
   18006ca93:	jb     0x18006cab0
   18006ca95:	mov    r8,QWORD PTR [rcx-0x8]
   18006ca99:	add    rcx,0xfffffffffffffff8
   18006ca9d:	sub    rcx,r8
   18006caa0:	cmp    rcx,0x20
   18006caa4:	jae    0x18006cadf
   18006caa6:	add    rax,0x28
   18006caaa:	mov    rdx,rax
   18006caad:	mov    rcx,r8
   18006cab0:	call   0x1801f30a0
   18006cab5:	jmp    0x18006cac3
   18006cab7:	lea    rcx,[rip+0xe1e4fc]        # 0x180e8afba
   18006cabe:	call   0x18007e810
   18006cac3:	movaps xmm6,XMMWORD PTR [rbp+0x0]
   18006cac7:	movaps xmm7,XMMWORD PTR [rbp+0x10]
   18006cacb:	add    rsp,0xa8
   18006cad2:	pop    rbx
   18006cad3:	pop    rdi
   18006cad4:	pop    rsi
   18006cad5:	pop    r12
   18006cad7:	pop    r13
   18006cad9:	pop    r14
   18006cadb:	pop    r15
   18006cadd:	pop    rbp
   18006cade:	ret
   18006cadf:	ud2
