#include "OptiScaler/inputs/FG/StreamlineXeFGFrame.h"
#include <cassert>
#include <iostream>
using namespace slxefg;
int main(){
 InputRoute route;assert(route.LegacyPresent());assert(route.Exact(100));assert(!route.LegacyPresent());
 InputRoute legacy;assert(legacy.LegacyPresent());legacy.LegacyWork(100);assert(legacy.LegacyPresent());
 assert(!legacy.Exact(100));assert(!legacy.LegacyPresent());assert(legacy.Exact(102));assert(!legacy.LegacyPresent());
 SlFrameTable<4> t; t.Reset(7);t.SelectViewport(0,true);
 auto zero=t.Open(0,0,1);assert(zero && !zero->key.frameToken.value());assert(!t.MarkPresent(0));
 auto a=t.Open(0,100,2);assert(a && a->localSerial==2);assert(!t.Global(0)); // bootstrap + positive are ambiguous
 auto b=t.Open(0,102,3);assert(b);assert(!t.Open(0,101,4));assert(!t.Open(1,102,4));assert(!t.Global(0));
 t.Reset(8);t.SelectViewport(0,true);a=t.Open(0,100,9);assert(a && a->key.sourceEpoch==8);
 assert(!t.Matches(b->key));assert(t.Global(0));
 Constants c;c.valid=true;c.mvX=0.5f;c.mvY=-1.0f;t.ConstantsFor(a->key,c);
 Resource r;r.identity=1;r.rect={13,17,1920,1080};r.presentLifetime=true;
 assert(ValidRect(r.rect,2000,1200));assert(!ValidRect({0,0,0,10},20,20));assert(!ValidRect({UINT32_MAX,0,2,1},UINT32_MAX,1));
 assert(t.ResourceFor(a->key,0,r));assert(t.ResourceFor(a->key,1,r));assert(!t.Prepare());
 assert(t.MarkPresent(100));auto p=t.Prepare();assert(p && p->constants.mvX*p->resources[1].rect.width==960);
 assert(t.Consume(a->key));assert(!t.Prepare());assert(!t.Open(0,100,10));
 b=t.Open(0,102,10);assert(b);r.rect={3,4,1600,900};t.ResourceFor(b->key,0,r);t.ResourceFor(b->key,1,r);t.ConstantsFor(b->key,c);t.MarkPresent(102);
 p=t.Prepare();assert(p && p->constants.mvX*p->resources[1].rect.width==800 && p->resources[1].rect.left==3);
 Resource cleared; t.ResourceFor(b->key,0,cleared);assert(!t.Prepare());t.ResourceFor(b->key,0,r);assert(t.Prepare());
 auto immediate=r;immediate.presentLifetime=false;immediate.sdkTagged=true;t.ResourceFor(b->key,0,immediate);
 t.ResourceFor(b->key,0,cleared);t.ResourceFor(b->key,0,r);assert(!t.Prepare()); // exposed IDs never revive
 t.SelectViewport(1,true);assert(!t.Open(0,103,11));t.SelectViewport(1,false);assert(!t.Open(0,103,11)); // context ambiguous sticky
 t.ResetSource(9);assert(!t.Open(0,104,12));t.Reset(10);t.SelectViewport(0,false);assert(!t.Open(0,1,1));t.SelectViewport(0,true);assert(t.Open(0,1,1));
 assert(!Finite(std::numeric_limits<float>::infinity()));assert(!Finite(std::numeric_limits<float>::quiet_NaN()));
 assert(!ResolveBoolean(-1,false,false));assert(ResolveBoolean(-1,true,false)==false);assert(ResolveBoolean(1,false,false)==true);
 RecordingBook book;auto s=book.Snapshot(17);assert(!s);book.Open(17);s=book.Snapshot(17);assert(s);int calls=0;
 assert(TagOnlyNow(*s,book,[&]{++calls;return true;}));assert(calls==1);assert(!book.Submitted(*s,21));
 book.Close(17);auto batch=book.Before(21,{17});book.After(batch);assert(book.Submitted(*s,21));assert(!book.Submitted(*s,22));
 book.Open(17);assert(!book.Submitted(*s,21));auto next=book.Snapshot(17);assert(next && next->recordingGeneration!=s->recordingGeneration);
 assert(!TagOnlyNow(*s,book,[&]{++calls;return true;}));assert(calls==1);
 book.Close(17);batch=book.Before(21,{17});book.Open(17);book.After(batch);assert(!book.Submitted(*next,21));
 book.Release(17);assert(!book.Snapshot(17));book.Open(17);assert(book.Snapshot(17)->recordingGeneration!=next->recordingGeneration);
 SlFrameTable<4> duplicateTable;duplicateTable.Reset(1);auto duplicateKey=duplicateTable.Open(0,100,1)->key;
 Resource exposed;exposed.identity=41;exposed.rect={0,0,16,16};exposed.state=7;exposed.sdkTagged=true;exposed.recording=RecordingStamp{81,1,1,100};
 assert(duplicateTable.ResourceFor(duplicateKey,0,exposed));auto variant=exposed;variant.state=17;variant.presentLifetime=true;variant.recording=RecordingStamp{82,2,1,100};
 assert(!duplicateTable.ResourceFor(duplicateKey,0,variant));assert(!duplicateTable.Current()->poisoned);assert(duplicateTable.Current()->resources[0].state==7 && duplicateTable.Current()->resources[0].recording==exposed.recording);
 ++variant.rect.left;assert(!duplicateTable.ResourceFor(duplicateKey,0,variant));assert(duplicateTable.Current()->poisoned);
 duplicateTable.Reset(2);duplicateKey=duplicateTable.Open(0,100,1)->key;assert(duplicateTable.ResourceFor(duplicateKey,2,exposed));variant=exposed;variant.state=17;assert(!duplicateTable.ResourceFor(duplicateKey,2,variant));assert(duplicateTable.Current()->poisoned);
 std::cout<<"PASS exact SL identity, zero/absent, viewports, DRS, rectangles, poison, immediate sink and recording/queue proof\n";
}
