#pragma once
// Lemmylevni 2.0 unit tests: tiny check helpers. Each test is one program; a failed CHECK exits 1.
#include <cstdio>
#include <cstdlib>
#define CHECK(cond)                                                                                                    \
    do                                                                                                                 \
    {                                                                                                                  \
        if (!(cond))                                                                                                   \
        {                                                                                                              \
            std::fprintf(stderr, "%s:%d: CHECK failed: %s\n", __FILE__, __LINE__, #cond);                             \
            std::exit(1);                                                                                              \
        }                                                                                                              \
    } while (0)
#define PASS(name)                                                                                                     \
    do                                                                                                                 \
    {                                                                                                                  \
        std::printf("PASS %s\n", name);                                                                                \
        return 0;                                                                                                      \
    } while (0)
