
static sl::Constants Good(){sl::Constants c;c.depthInverted=sl::Boolean::eFalse;c.motionVectorsJittered=sl::Boolean::eFalse;c.motionVectorsDilated=sl::Boolean::eFalse;c.orthographicProjection=sl::Boolean::eFalse;c.reset=sl::Boolean::eFalse;c.mvecScale={1,1};c.cameraNear=.1f;c.cameraFar=1000;c.cameraFOV=1;c.cameraAspectRatio=1.777f;return c;}
int main(){XeFG_Dx12 fg;Swap swap;State::Instance().currentFG=&fg;State::Instance().currentFGSwapchain=&swap;Sl_Inputs in;
 auto present=[&]{fg.Mutex.lock(2);const bool ok=in.modernPresent(&fg);FinishNativePresent103(in,fg);fg.Mutex.unlockThis(2);return ok;};
 assert(in.modernConstants(Good(),100,0));assert(in.modernConstants(Good(),101,0));assert(fg.starts==2);
 ID3D12Resource depth,motion;motion.desc.Format=DXGI_FORMAT_R16G16_FLOAT;
 sl::Resource d{},m{};d.native=&depth;m.native=&motion;
 sl::ResourceTag td{},tm{};td.resource=&d;td.type=sl::kBufferTypeDepth;tm.resource=&m;tm.type=sl::kBufferTypeMotionVectors;
 td.lifecycle=tm.lifecycle=sl::eValidUntilPresent;
 auto tag=[&](unsigned token){assert(in.modernResource(td,nullptr,token,0));assert(in.modernResource(tm,nullptr,token,0));};
 tag(100);tag(101);
 assert(fg.starts==2 && "late tags for a known exact frame must retain its original serial");
 in.modernMarkPresent(100);assert(present());assert(fg.presents==1 && fg.constantsIndex==1);
 assert(fg.tagged.size()==2 && fg.tagged[0].frameIndex==1 && fg.tagged[1].frameIndex==1);
 assert(!in._modern->table.Find(101)->resources[0].identity && "future UNTIL_PRESENT declarations expire at the boundary");
 tag(101);in.modernMarkPresent(101);assert(present());assert(fg.presents==2 && fg.starts==2 && fg.constantsIndex==2);
 assert(fg.tagged.size()==4 && fg.tagged[2].frameIndex==2 && fg.tagged[3].frameIndex==2);
 in.modernMarkPresent(100);assert(!present());assert(fg.presents==2);
 // A skipped real owning boundary needs no provider lease and cannot release
 // its retained COM payload. Foreign/null providers cannot alter this source.
 assert(in.modernConstants(Good(),200,0));tag(200);in.modernMarkPresent(200);
 XeFG_Dx12 foreign;in.modernSkipPresent(&foreign);in.modernSkipPresent(nullptr);
 assert(in._modern->table.Prepare());
 const int depthRefs=depth.refs,motionRefs=motion.refs;
 const auto tags=fg.tagged.size();const int starts=fg.starts;
 fg.Mutex.lock(44);in.modernSkipPresent(&fg);fg.Mutex.unlockThis(44);
 assert(!in._modern->table.Prepare() && !in._modern->table.Inspect().presentToken);
 assert(!in._modern->inputKey && !in._modern->preparedInput);
 assert(depth.refs==depthRefs && motion.refs==motionRefs && fg.tagged.size()==tags && fg.starts==starts);
 assert(!in.modernConstants(Good(),200,0));
 assert(in.modernConstants(Good(),201,0));assert(!present());
 assert(fg.tagged.size()==tags && fg.presents==2);
 assert(in.modernConstants(Good(),202,0));tag(202);in.modernMarkPresent(202);assert(present());
 assert(fg.presents==3);
}
