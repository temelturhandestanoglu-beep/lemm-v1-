#pragma once
#include <string>
#include <map>
#include <cstdint>
#include <algorithm>
#include <cstring>
using DWORD=uint32_t;using BOOL=int;
struct FakeHandle{std::string name;size_t offset=0;bool mutex=false;};using HANDLE=FakeHandle*;
#define INVALID_HANDLE_VALUE ((HANDLE)(intptr_t)-1)
inline constexpr int FALSE=0;
inline constexpr DWORD GENERIC_READ=1,GENERIC_WRITE=2,FILE_SHARE_READ=1,FILE_SHARE_WRITE=2,FILE_SHARE_DELETE=4,FILE_READ_ATTRIBUTES=128,OPEN_EXISTING=3,CREATE_NEW=1,FILE_ATTRIBUTE_NORMAL=0,MOVEFILE_WRITE_THROUGH=8,MOVEFILE_REPLACE_EXISTING=1,WAIT_OBJECT_0=0,WAIT_ABANDONED=0x80,WAIT_TIMEOUT=258,ERROR_FILE_NOT_FOUND=2,ERROR_FILE_EXISTS=80,ERROR_ALREADY_EXISTS=183;
struct LARGE_INTEGER{long long QuadPart=0;};
namespace fake {inline std::map<std::string,std::string> files;inline DWORD error=0;inline bool badRead=false,badFlush=false,badPublish=false,timeout=false,abandoned=false,destructiveReplace=false;inline int bytesBeforeFailure=-1,maxChunk=1000000,handles=0,locked=0,flushes=0,publishCalls=0,failPublishCall=0;}
template<class C>std::string path(const C* p){std::string s;while(*p)s.push_back(char(*p++));return s;}
struct FILETIME{DWORD dwLowDateTime=0,dwHighDateTime=0;};
struct WIN32_FILE_ATTRIBUTE_DATA {FILETIME ftLastWriteTime;DWORD nFileSizeLow=0;};
struct BY_HANDLE_FILE_INFORMATION {FILETIME ftLastWriteTime;DWORD nFileSizeHigh=0,nFileSizeLow=0,nFileIndexHigh=0,nFileIndexLow=0,dwVolumeSerialNumber=1;};
inline constexpr int GetFileExInfoStandard=0;
namespace fake {inline std::map<std::string,uint64_t> ids;inline uint64_t serial=0;}
inline BOOL GetFileAttributesExA(const char* name,int,WIN32_FILE_ATTRIBUTE_DATA* info){auto i=fake::files.find(name);if(i==fake::files.end())return 0;info->ftLastWriteTime.dwLowDateTime=42;info->nFileSizeLow=i->second.size();return 1;}
inline BOOL GetFileInformationByHandle(HANDLE h,BY_HANDLE_FILE_INFORMATION* info){if(!fake::ids.contains(h->name))fake::ids[h->name]=++fake::serial;info->ftLastWriteTime.dwLowDateTime=42;info->nFileSizeLow=fake::files[h->name].size();info->nFileIndexLow=fake::ids[h->name];return 1;}
inline DWORD GetCurrentProcessId(){return 123;}inline DWORD GetLastError(){return fake::error;}
inline HANDLE CreateMutexW(void*,BOOL,const wchar_t*){++fake::handles;return new FakeHandle{"",0,true};}
inline DWORD WaitForSingleObject(HANDLE,DWORD){if(fake::timeout)return WAIT_TIMEOUT;++fake::locked;return fake::abandoned?WAIT_ABANDONED:WAIT_OBJECT_0;}
inline BOOL ReleaseMutex(HANDLE){--fake::locked;return 1;}inline BOOL CloseHandle(HANDLE h){delete h;--fake::handles;return 1;}
template<class C>HANDLE CreateFileW(const C* n,DWORD,DWORD,void*,DWORD mode,DWORD,void*){
 auto s=path(n);if(mode==CREATE_NEW){if(fake::files.contains(s)){fake::error=ERROR_FILE_EXISTS;return INVALID_HANDLE_VALUE;}fake::files[s]="";fake::ids[s]=++fake::serial;}
 else if(!fake::files.contains(s)){fake::error=ERROR_FILE_NOT_FOUND;return INVALID_HANDLE_VALUE;}
 ++fake::handles;return new FakeHandle{s};
}
inline DWORD GetTickCount(){return 123;}
inline BOOL GetFileSizeEx(HANDLE h,LARGE_INTEGER* s){if(fake::badRead)return 0;s->QuadPart=fake::files[h->name].size();return 1;}
inline BOOL ReadFile(HANDLE h,void* out,DWORD n,DWORD* done,void*){auto&s=fake::files[h->name];*done=std::min<size_t>(n,s.size()-h->offset);std::memcpy(out,s.data()+h->offset,*done);h->offset+=*done;return 1;}
inline BOOL WriteFile(HANDLE h,const void* in,DWORD n,DWORD* done,void*){
 if(fake::bytesBeforeFailure==0){*done=0;return 0;}auto count=std::min<int>(n,fake::maxChunk);if(fake::bytesBeforeFailure>0)count=std::min(count,fake::bytesBeforeFailure);
 fake::files[h->name].append((const char*)in,count);*done=count;if(fake::bytesBeforeFailure>0)fake::bytesBeforeFailure-=count;return 1;
}
inline BOOL FlushFileBuffers(HANDLE){++fake::flushes;return !fake::badFlush;}
template<class C>BOOL DeleteFileW(const C* n){return fake::files.erase(path(n));}
template<class C>BOOL ReplaceFileW(const C* dst,const C* src,void*,DWORD,void*,void*){if(++fake::publishCalls==fake::failPublishCall)return 0;if(fake::destructiveReplace){fake::files.erase(path(dst));return 0;}if(fake::badPublish||!fake::files.contains(path(dst)))return 0;fake::files[path(dst)]=fake::files[path(src)];fake::files.erase(path(src));fake::ids[path(dst)]=fake::ids[path(src)];fake::ids.erase(path(src));return 1;}
template<class C>BOOL MoveFileExW(const C* src,const C* dst,DWORD flags){if(++fake::publishCalls==fake::failPublishCall)return 0;if(fake::badPublish||(!(flags&MOVEFILE_REPLACE_EXISTING)&&fake::files.contains(path(dst))))return 0;fake::files[path(dst)]=fake::files[path(src)];fake::files.erase(path(src));fake::ids[path(dst)]=fake::ids[path(src)];fake::ids.erase(path(src));return 1;}
