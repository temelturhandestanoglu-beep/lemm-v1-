0021f730 mov qword ptr [rsp + 0x20], r9
0021f735 push rbp
0021f736 push rbx
0021f737 push rsi
0021f738 push rdi
0021f739 push r12
0021f73b push r13
0021f73d push r14
0021f73f push r15
0021f741 lea rbp, [rsp - 0x28]
0021f746 sub rsp, 0x128
0021f74d mov rax, qword ptr [rip + 0x139ab54]
0021f754 xor rax, rsp
0021f757 mov qword ptr [rbp + 0x10], rax
0021f75b mov rbx, r9
0021f75e mov r13d, r8d
0021f761 mov r12d, edx
0021f764 mov rdi, rcx
0021f767 mov rax, qword ptr [rbp + 0x90]
0021f76e mov qword ptr [rsp + 0x48], rax
0021f773 mov rax, qword ptr [rbp + 0x98]
0021f77a cmp qword ptr [rax], 0
0021f77e jne 0x21f787
0021f780 xor eax, eax
0021f782 jmp 0x21f994
0021f787 mov rcx, qword ptr [rcx + 0x28]
0021f78b movzx r15d, byte ptr [rbp + 0xa0]
0021f793 test rcx, rcx
0021f796 je 0x21f7b5
0021f798 shr r9, 0x20
0021f79c mov edx, 0x32
0021f7a1 mov r8d, 1
0021f7a7 test r15b, r15b
0021f7aa cmovne r8d, edx
0021f7ae mov edx, ebx
0021f7b0 call 0xc860
0021f7b5 mov edx, 0x3e8
0021f7ba mov rcx, qword ptr [rdi + 0x160]
0021f7c1 call qword ptr [rip + 0x13b89b1]
0021f7c7 mov dword ptr [rsp + 0x70], 0
0021f7cf mov byte ptr [rsp + 0x74], 0
0021f7d4 mov rsi, qword ptr [rip + 0x135afed]
0021f7db cmp dword ptr [rsi], 5
0021f7de jbe 0x21f7f9
0021f7e0 lea rdx, [rsp + 0x78]
0021f7e5 mov ecx, 3
0021f7ea call qword ptr [rip + 0x13b8858]
0021f7f0 mov rsi, qword ptr [rip + 0x135afd1]
0021f7f7 jmp 0x21f801
0021f7f9 xorps xmm0, xmm0
0021f7fc movups xmmword ptr [rsp + 0x78], xmm0
0021f801 mov dword ptr [rsp + 0x70], 1
0021f809 mov r14d, dword ptr [rbp + 0x8c]
0021f810 cmp dword ptr [rsi], 5
0021f813 jbe 0x21f914
0021f819 mov byte ptr [rsp + 0x30], r15b
0021f81e mov dword ptr [rsp + 0x34], r13d
0021f823 mov dword ptr [rsp + 0x38], r12d
0021f828 mov dword ptr [rsp + 0x3c], r14d
0021f82d mov dword ptr [rsp + 0x40], ebx
0021f831 lea rcx, [rsp + 0x70]
0021f836 call 0xf370
0021f83b mov r9, rax
0021f83e lea rax, [rsp + 0x30]
0021f843 mov qword ptr [rbp], rax
0021f847 mov qword ptr [rbp + 8], 1
0021f84f xor ecx, ecx
0021f851 lea rax, [rsp + 0x34]
0021f856 mov qword ptr [rbp - 0x10], rax
0021f85a mov qword ptr [rbp - 8], 4
0021f862 lea rax, [rsp + 0x38]
0021f867 mov qword ptr [rbp - 0x20], rax
0021f86b mov qword ptr [rbp - 0x18], 4
0021f873 lea rax, [rsp + 0x3c]
0021f878 mov qword ptr [rbp - 0x30], rax
0021f87c mov qword ptr [rbp - 0x28], 4
0021f884 lea rax, [rsp + 0x40]
0021f889 mov qword ptr [rbp - 0x40], rax
0021f88d mov qword ptr [rbp - 0x38], 4
0021f895 mov dword ptr [rsp + 0x50], 0xb000000
0021f89d movzx eax, word ptr [rip + 0x13690cc]
0021f8a4 mov dword ptr [rsp + 0x54], eax
0021f8a8 mov qword ptr [rsp + 0x58], rcx
0021f8ad mov rax, qword ptr [rsi + 8]
0021f8b1 mov qword ptr [rbp - 0x60], rax
0021f8b5 movzx eax, word ptr [rax]
0021f8b8 mov dword ptr [rbp - 0x58], eax
0021f8bb mov dword ptr [rbp - 0x54], 2
0021f8c2 lea rax, [rip + 0x13690b1]
0021f8c9 mov qword ptr [rbp - 0x50], rax
0021f8cd mov dword ptr [rbp - 0x48], 0x5a
0021f8d4 mov dword ptr [rbp - 0x44], 1
0021f8db lea rax, [rip + 0x136935a]
0021f8e2 lea rcx, [rip + 0x13686a7]
0021f8e9 sub eax, ecx
0021f8eb mov dword ptr [rsp + 0x44], eax
0021f8ef lea rax, [rbp - 0x60]
0021f8f3 mov qword ptr [rsp + 0x28], rax
0021f8f8 mov dword ptr [rsp + 0x20], 7
0021f900 lea r8, [rsp + 0x78]
0021f905 lea rdx, [rsp + 0x50]
0021f90a mov rcx, qword ptr [rsi + 0x20]
0021f90e call qword ptr [rip + 0x13b871c]
0021f914 lea rax, [rsp + 0x70]
0021f919 mov qword ptr [rsp + 0x60], rax
0021f91e mov byte ptr [rsp + 0x68], 0
0021f923 cmp byte ptr [rdi + 0x64], 0
0021f927 je 0x21f946
0021f929 mov rcx, qword ptr [rdi + 0x30]
0021f92d test rcx, rcx
0021f930 je 0x21f946
0021f932 mov eax, dword ptr [rdi + 0x60]
0021f935 shr eax, 1
0021f937 test al, 1
0021f939 je 0x21f946
0021f93b mov edx, r14d
0021f93e mov rcx, qword ptr [rcx]
0021f941 call 0xf4c0
0021f946 mov rcx, qword ptr [rdi + 0x18]
0021f94a mov rax, qword ptr [rcx]
0021f94d mov r9, qword ptr [rsp + 0x48]
0021f952 mov r8d, r13d
0021f955 mov edx, r12d
0021f958 mov rax, qword ptr [rax + 0xb0]
0021f95f call qword ptr [rip + 0x13c36bb]
0021f965 mov ebx, eax
0021f967 lea rcx, [rsp + 0x60]
0021f96c call 0x21d2c0
0021f971 nop 
0021f972 cmp dword ptr [rsp + 0x70], 1
0021f977 jne 0x21f992
0021f979 mov dword ptr [rsp + 0x70], 2
0021f981 lea rdx, [rsp + 0x78]
0021f986 mov rcx, qword ptr [rip + 0x135ae3b]
0021f98d call 0x27d0
0021f992 mov eax, ebx
0021f994 mov rcx, qword ptr [rbp + 0x10]
0021f998 xor rcx, rsp
0021f99b call 0x7ef0
0021f9a0 add rsp, 0x128
0021f9a7 pop r15
0021f9a9 pop r14
0021f9ab pop r13
0021f9ad pop r12
0021f9af pop rdi
0021f9b0 pop rsi
0021f9b1 pop rbx
0021f9b2 pop rbp
0021f9b3 ret 
