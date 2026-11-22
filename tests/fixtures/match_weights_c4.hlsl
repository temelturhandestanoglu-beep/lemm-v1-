// Exact depth helpers, LookWeight and Match window excerpt from ed15861.
float MatchDistance(int2 p) {
    int2 q=p-gCurrentBase;
    float d=gMatchDepth[q.y*CurrentPitch()+q.x];
    return 1.0 / max(reversed != 0 ? d : 1.0 - d, 1e-6);
}

// How much a sample at distance z counts beside one at zc: about 1 on the same surface, little across a depth edge.
float SameSurface(float z, float zc)
{
    float rel = abs(z - zc) / max(min(z, zc), 1e-6);
    return max(exp(-rel * rel / 0.01), 0.02);
}

float LookWeight(float l, float lc, float2 offset)
{
    float dl = (l - lc) / lookRange;
    return max(exp(-dl * dl - 0.5 * dot(offset, offset) / (lookDistance * lookDistance)), 0.02);
}
// Match window
float w[16];
    float zc = depthMatching != 0 ? MatchDistance(p) : 0.0;

    [unroll] for (int wj = 0; wj < 4; ++wj)
        [unroll] for (int wi = 0; wi < 4; ++wi)
        {
            int2 q = clamp(p + int2(2 * wi - 3, 2 * wj - 3), 0, int2(size) - 1);
            w[wj * 4 + wi] = depthMatching != 0 ? SameSurface(MatchDistance(q), zc) : 1.0;
        }

    // The current frame's window, loaded once for every candidate and search offset below.
    float cur[16];

    [unroll] for (int cj = 0; cj < 4; ++cj)
        [unroll] for (int ci = 0; ci < 4; ++ci)
            cur[cj * 4 + ci] = CurrentAt(int3(clamp(p + int2(2 * ci - 3, 2 * cj - 3), 0, int2(size) - 1), 0));

    // On the finest level the samples also count by how near their brightness is to this pixel's: without depth the depth
    // weights' counterpart, so the edge of a thing that looks different does not decide the match beside it, and with depth
    // on top of them, which keeps a misaligned depth from doing the same. The weights are then scaled back to the sum they
    // had: the cost and the sub-pixel step do not change with a common scale, but the confidence below is a sum over the
    // weights, and so its knee keeps the meaning it has with the depth weights alone.
    if (lookWeights != 0)
    {
        const float lc = CurrentAt(int3(p, 0));
        float before = 0.0, after = 0.0;

        [unroll] for (int lj = 0; lj < 4; ++lj)
            [unroll] for (int li = 0; li < 4; ++li)
            {
                before += w[lj * 4 + li];
                w[lj * 4 + li] *= LookWeight(cur[lj * 4 + li], lc, float2(2 * li - 3, 2 * lj - 3));
                after += w[lj * 4 + li];
            }

        [unroll] for (int ls = 0; ls < 16; ++ls)
            w[ls] *= before / after;
    }

    // The candidates for where to search: no motion, the coarser level's answer at the cells around this pixel (doubled, it is
    // in this level's pixels) and the last frame's flow here. The one that matches
    // best is where the search starts, so a steady pan carries over from frame to frame and an edge is not stuck with the
    // answer of a cell that lies across it.
    // The weights are invariant across this pixel's candidates and LK steps.
    // Retain the original 16-add order, once; no other pixel supplies this sum.
    float weightTotal=0.0;
    [unroll] for(int weightIndex=0;weightIndex<16;++weightIndex)weightTotal+=w[weightIndex];
