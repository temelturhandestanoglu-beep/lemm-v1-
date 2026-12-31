"""Only run on a newly created private copy of the pinned Neverball source."""
import sys
from pathlib import Path

def wire(src):
    def add(file,needle,before='',after=''):
        path=src/'ball'/file
        s=path.read_text()
        if s.count(needle)!=1: raise ValueError((path,needle))
        path.write_text(s.replace(needle,before+needle+after))
    add('main.c','static int handle_key_dn(SDL_Event *e)',before='''
#include "st_play.h"
#include "st_fail.h"
extern void nr_begin(void), nr_finish(void), nr_present(void);
extern void nr_poll(int), nr_stop(void);
extern int nr_key(SDL_KeyboardEvent *);
''')
    add('main.c','d = handle_key_dn(&e);',before='if (!nr_key(&e.key)) ')
    add('main.c','d = handle_key_up(&e);',before='if (!nr_key(&e.key)) ')
    add('main.c','int running = loop();',before='''nr_poll(curr_state()==&st_level?1:curr_state()==&st_play_loop?2:
        curr_state()==&st_play_ready?3:curr_state()==&st_fail?4:0);
    ''')
    add('main.c','st_paint(0.001f * now);',before='nr_begin();\n            ',after='\n            nr_finish();')
    add('main.c','video_swap();',after='\n            nr_present();')
    add('main.c','video_quit();',before='nr_stop();\n    ')
    add('main.c','fetch_enable(config_get_d(CONFIG_ONLINE));',before='config_set_d(CONFIG_ONLINE,0);\n    ')
    add('st_play.c','static void play_loop_paint(int id, float t)\n{\n    game_client_draw(0, t);',
        before='extern void nr_scene(float);\n',after='\n    nr_scene(t);')
    add('game_client.c','void game_client_draw(int pose, float t)',before="""
void nr_redraw(float t)
{
    video_clear();
    game_draw(&gd, 0, t);
}
""")
    add('game_server.c','static void game_server_iter(float dt)\n{',before='extern void nr_tick(const float *);\n',after='\n    nr_tick(vary.uv->p);')
if __name__=='__main__': wire(Path(sys.argv[1]))
