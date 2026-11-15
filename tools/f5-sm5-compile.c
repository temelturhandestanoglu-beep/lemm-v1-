#define WIN32_LEAN_AND_MEAN
#define COBJMACROS
#include <windows.h>
#include <d3dcompiler.h>

static char command[8192];
static char* args[7];
static DWORD length(const char* p){DWORD n=0;while(p[n])++n;return n;}
static void message(const char* p){DWORD n;WriteFile(GetStdHandle(STD_ERROR_HANDLE),p,length(p),&n,0);}
static void fail(const char* p,UINT result){message(p);ExitProcess(result);}
void entry(void){
    const char* original=GetCommandLineA();DWORD n=length(original);
    if(n>=sizeof(command))fail("command too long\n",2);
    for(DWORD k=0;k<=n;++k)command[k]=original[k];
    unsigned count=0;char* p=command;
    while(*p){while(*p==' '||*p=='\t')++p;if(!*p)break;
        if(count==7)fail("too many arguments\n",2);
        if(*p=='"'){args[count++]=++p;while(*p&&*p!='"')++p;if(!*p)fail("unterminated quote\n",2);*p++=0;
            if(*p&&*p!=' '&&*p!='\t')fail("unsupported quoted argument\n",2);
        }else{args[count++]=p;while(*p&&*p!=' '&&*p!='\t')++p;if(*p)*p++=0;}
    }
    if(count<3||count>5)fail("usage: compile.exe input.hlsl output.cso [entry=Smooth] [source-name]\n",2);
    message("direct Microsoft D3DCompile cs_5_0 O3\n");
    HANDLE input=CreateFileA(args[1],GENERIC_READ,FILE_SHARE_READ,0,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,0);
    if(input==INVALID_HANDLE_VALUE)fail("input open failed\n",3);
    DWORD high=0,size=GetFileSize(input,&high),read=0;
    if(high||size==INVALID_FILE_SIZE||size>8*1024*1024)fail("invalid source size\n",3);
    char* source=(char*)HeapAlloc(GetProcessHeap(),0,size+1);
    if(!source)fail("source allocation failed\n",3);
    if(!ReadFile(input,source,size,&read,0)||read!=size)fail("source read failed\n",3);
    CloseHandle(input);source[size]=0;
    ID3DBlob *code=0,*errors=0;
    HRESULT result=D3DCompile(source,size,count==5?args[4]:args[1],0,0,count>=4?args[3]:"Smooth","cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&code,&errors);
    if(errors){DWORD written;WriteFile(GetStdHandle(STD_ERROR_HANDLE),ID3D10Blob_GetBufferPointer(errors),(DWORD)ID3D10Blob_GetBufferSize(errors),&written,0);ID3D10Blob_Release(errors);}
    if(FAILED(result)||!code)fail("D3DCompile failed\n",4);
    HANDLE output=CreateFileA(args[2],GENERIC_WRITE,0,0,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,0);
    if(output==INVALID_HANDLE_VALUE)fail("output open failed (must be new)\n",5);
    DWORD bytes=(DWORD)ID3D10Blob_GetBufferSize(code),written=0;
    if(!WriteFile(output,ID3D10Blob_GetBufferPointer(code),bytes,&written,0)||written!=bytes)fail("output write failed\n",5);
    if(!CloseHandle(output))fail("output close failed\n",5);
    ID3D10Blob_Release(code);HeapFree(GetProcessHeap(),0,source);
    message("D3DCompile success\n");ExitProcess(0);
}
