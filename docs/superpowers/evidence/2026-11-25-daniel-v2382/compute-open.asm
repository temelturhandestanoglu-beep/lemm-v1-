
/workspace/scratch/e10ddb10c52d/recovery-assets/fixtures/neuralhub_host.dll:     file format pei-x86-64


Disassembly of section .text:

0000000180090de0 <.text+0x8fde0>:
   180090de0:	push   rbp
   180090de1:	push   rsi
   180090de2:	push   rdi
   180090de3:	push   rbx
   180090de4:	sub    rsp,0x48
   180090de8:	lea    rbp,[rsp+0x40]
   180090ded:	mov    QWORD PTR [rbp+0x0],0xfffffffffffffffe
   180090df5:	mov    rsi,rdx
   180090df8:	mov    rdi,rcx
   180090dfb:	lea    rcx,[rip+0xe67ca6]        # 0x180ef8aa8
   180090e02:	call   0x1801ee694
   180090e07:	test   eax,eax
   180090e09:	jne    0x180090fec
   180090e0f:	cmp    DWORD PTR [rip+0xe67cdb],0x7fffffff        # 0x180ef8af4
   180090e19:	je     0x180090ff6
   180090e1f:	mov    eax,DWORD PTR [rip+0xe67cd3]        # 0x180ef8af8
   180090e25:	test   eax,eax
   180090e27:	setns  cl
   180090e2a:	mov    rdx,QWORD PTR [rip+0xe67d5f]        # 0x180ef8b90
   180090e31:	test   rdx,rdx
   180090e34:	sete   r8b
   180090e38:	mov    r9,QWORD PTR [rip+0xe67bf9]        # 0x180ef8a38
   180090e3f:	test   r9,r9
   180090e42:	sete   r10b
   180090e46:	or     r10b,r8b
   180090e49:	cmp    rdx,r9
   180090e4c:	sete   dl
   180090e4f:	or     dl,cl
   180090e51:	or     dl,r10b
   180090e54:	jne    0x180090e84
   180090e56:	lea    rcx,[rip+0xdd8b87]        # 0x180e699e4
   180090e5d:	call   0x18007e810
   180090e62:	mov    DWORD PTR [rip+0xe67c8c],0x0        # 0x180ef8af8
   180090e6c:	mov    QWORD PTR [rip+0xe67d19],0x0        # 0x180ef8b90
   180090e77:	xor    ecx,ecx
   180090e79:	call   0x1801d2920
   180090e7e:	mov    eax,DWORD PTR [rip+0xe67c74]        # 0x180ef8af8
   180090e84:	test   eax,eax
   180090e86:	je     0x180090ec5
   180090e88:	lea    rdx,[rip+0xe67c71]        # 0x180ef8b00
   180090e8f:	cmp    rsi,rdx
   180090e92:	je     0x180090eba
   180090e94:	mov    r8,QWORD PTR [rip+0xe67c75]        # 0x180ef8b10
   180090e9b:	cmp    QWORD PTR [rip+0xe67c75],0x10        # 0x180ef8b18
   180090ea3:	jb     0x180090eac
   180090ea5:	mov    rdx,QWORD PTR [rip+0xe67c54]        # 0x180ef8b00
   180090eac:	mov    rcx,rsi
   180090eaf:	call   0x1800ff630
   180090eb4:	mov    eax,DWORD PTR [rip+0xe67c3e]        # 0x180ef8af8
   180090eba:	test   eax,eax
   180090ebc:	setg   dil
   180090ec0:	jmp    0x180090fd5
   180090ec5:	cmp    DWORD PTR [rdi+0x8],0x1
   180090ec9:	jne    0x180090f32
   180090ecb:	cmp    QWORD PTR [rip+0xe67b65],0x0        # 0x180ef8a38
   180090ed3:	je     0x180090f32
   180090ed5:	mov    rcx,QWORD PTR [rdi]
   180090ed8:	call   0x180006970
   180090edd:	xorps  xmm0,xmm0
   180090ee0:	movaps XMMWORD PTR [rbp-0x20],xmm0
   180090ee4:	mov    QWORD PTR [rbp-0x10],0x0
   180090eec:	mov    QWORD PTR [rbp-0x8],0xf
   180090ef4:	mov    rcx,QWORD PTR [rip+0xe67b3d]        # 0x180ef8a38
   180090efb:	lea    rdx,[rbp-0x20]
   180090eff:	call   0x1800d22d0
   180090f04:	mov    edi,eax
   180090f06:	test   al,al
   180090f08:	je     0x180090f4e
   180090f0a:	mov    DWORD PTR [rip+0xe67be4],0x1        # 0x180ef8af8
   180090f14:	mov    QWORD PTR [rip+0xe67bf1],0x0        # 0x180ef8b10
   180090f1f:	cmp    QWORD PTR [rip+0xe67bf1],0x10        # 0x180ef8b18
   180090f27:	jb     0x180090f7b
   180090f29:	mov    rax,QWORD PTR [rip+0xe67bd0]        # 0x180ef8b00
   180090f30:	jmp    0x180090f82
   180090f32:	lea    rdx,[rip+0xdf6804]        # 0x180e8773d
   180090f39:	mov    r8d,0x36
   180090f3f:	mov    rcx,rsi
   180090f42:	call   0x1800ff630
   180090f47:	xor    edi,edi
   180090f49:	jmp    0x180090fd5
   180090f4e:	lea    rbx,[rbp-0x20]
   180090f52:	mov    rcx,rbx
   180090f55:	call   0x1800d32c0
   180090f5a:	cmp    rsi,rbx
   180090f5d:	je     0x180090f9a
   180090f5f:	mov    r8,QWORD PTR [rbp-0x10]
   180090f63:	cmp    QWORD PTR [rbp-0x8],0x10
   180090f68:	jb     0x180090f6e
   180090f6a:	mov    rbx,QWORD PTR [rbp-0x20]
   180090f6e:	mov    rcx,rsi
   180090f71:	mov    rdx,rbx
   180090f74:	call   0x1800ff630
   180090f79:	jmp    0x180090f9a
   180090f7b:	lea    rax,[rip+0xe67b7e]        # 0x180ef8b00
   180090f82:	mov    BYTE PTR [rax],0x0
   180090f85:	mov    QWORD PTR [rsi+0x10],0x0
   180090f8d:	cmp    QWORD PTR [rsi+0x18],0x10
   180090f92:	jb     0x180090f97
   180090f94:	mov    rsi,QWORD PTR [rsi]
   180090f97:	mov    BYTE PTR [rsi],0x0
   180090f9a:	mov    rax,QWORD PTR [rbp-0x8]
   180090f9e:	cmp    rax,0x10
   180090fa2:	jb     0x180090fd5
   180090fa4:	mov    rcx,QWORD PTR [rbp-0x20]
   180090fa8:	lea    rdx,[rax+0x1]
   180090fac:	cmp    rdx,0x1000
   180090fb3:	jb     0x180090fd0
   180090fb5:	mov    r8,QWORD PTR [rcx-0x8]
   180090fb9:	add    rcx,0xfffffffffffffff8
   180090fbd:	sub    rcx,r8
   180090fc0:	cmp    rcx,0x20
   180090fc4:	jae    0x18009100a
   180090fc6:	add    rax,0x28
   180090fca:	mov    rdx,rax
   180090fcd:	mov    rcx,r8
   180090fd0:	call   0x1801f30a0
   180090fd5:	lea    rcx,[rip+0xe67acc]        # 0x180ef8aa8
   180090fdc:	call   0x1801ee6c0
   180090fe1:	mov    eax,edi
   180090fe3:	add    rsp,0x48
   180090fe7:	pop    rbx
   180090fe8:	pop    rdi
   180090fe9:	pop    rsi
   180090fea:	pop    rbp
   180090feb:	ret
   180090fec:	mov    ecx,0x5
   180090ff1:	call   0x1801edd50
   180090ff6:	mov    DWORD PTR [rip+0xe67af4],0x7ffffffe        # 0x180ef8af4
   180091000:	mov    ecx,0x6
   180091005:	call   0x1801edd50
   18009100a:	ud2
