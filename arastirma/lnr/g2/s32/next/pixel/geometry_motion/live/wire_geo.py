"""Original source-level taps applied exclusively to a pinned research build."""
def append_geometry(src):
    def patch(file,key,value):
        f=src/file
        s=f.read_text()
        if s.count(key)!=1:raise ValueError((file,key))
        f.write_text(s.replace(key,value))
    patch('ball/st_play.c','    game_client_draw(0, t);\n    nr_scene(t);',
          '    extern void geo_begin(void);\n    geo_begin();\n    game_client_draw(0, t);\n    nr_scene(t);')
    patch('ball/game_draw.c','static void game_draw_balls(','extern void geo_group(int);\nstatic void game_draw_balls(')
    patch('ball/game_draw.c','            item_draw(rend, hp, bill_M ? B : NULL, t);',
          '            geo_group(hi+3);\n            item_draw(rend, hp, bill_M ? B : NULL, t);\n            geo_group(0);')
    patch('ball/game_draw.c','            game_draw_items(rend, draw->vary, M, t);',
          '            game_draw_items(rend, draw->vary, M, t);\n            if(d>0)geo_group(1);')
    patch('ball/game_draw.c','            /* Draw the ball. */\n\n            game_draw_balls(rend, draw->vary, M, t);',
          '            if(d>0)geo_group(2);\n            game_draw_balls(rend, draw->vary, M, t);\n            geo_group(0);')
    patch('ball/game_draw.c','            game_draw_fore(&rend, gd, pose, T, +1, t);',
          '            geo_group(-1);\n            game_draw_fore(&rend, gd, pose, T, +1, t);\n            geo_group(-2);')
    patch('share/solid_draw.c','        glDrawElements(GL_TRIANGLES, mp->ebc, GL_UNSIGNED_SHORT, 0);',
          '''        glDrawElements(GL_TRIANGLES, mp->ebc, GL_UNSIGNED_SHORT, 0);
        extern void geo_mesh(unsigned,unsigned,int);
        geo_mesh(mp->vbo,mp->ebc,p);''')
