// Second experiment: keep the full address space, encode only truly uniform cells.
// Valid depths are positive and the null guide is zero. Its high bit is free.
uint2 readExact(int2 p)
{
    int2 base=int2(uint2(p)/BLOCK*BLOCK);
    uint2 head=Previous.Load(int3(base,0));
    if((head.x&0x80000000u)!=0) return uint2(head.x&0x7fffffffu,head.y);
    if(all(base==p)) return head;
    return Previous.Load(int3(p,0));
}
groupshared uint2 copyGuide[64];
groupshared uint uniformCell[64/(BLOCK*BLOCK)];
