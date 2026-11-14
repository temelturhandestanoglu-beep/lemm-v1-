        const float w = float(in.width), h = float(in.height), rw = float(in.renderWidth), rh = float(in.renderHeight);
        // The source textures: full-size with the frame in their top-left, or (separate layout) the frame's own size.
        const float sw = in.target ? rw : w, sh = in.target ? rh : h;
        // Only the separate, post-NR FG output changes. The in-place path feeds
        // NR and retains its original bilinear arithmetic, as does native 1x.
        const bool surface = in.target && in.realDepth && (rw != w || rh != h);
        const float constants[12] = { rw / sw, rh / sh, (rw - 0.5f) / sw, (rh - 0.5f) / sh, w / rw, h / rh,
                                      1.f / w,  1.f / h, sw, sh, surface ? 1.f : 0.f,
                                      in.depthReversed ? 1.f : 0.f };
