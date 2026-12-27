#include <gum/guminterceptor.h>
/* All shared state is host-allocated. Try-lock never blocks the game's thread. */
extern unsigned char try_lock(void *lock);
extern void release_lock(void *lock);
extern unsigned long long tick(void);
typedef unsigned long long U;
typedef unsigned int I;
typedef struct { U control,binding,first,last; float clock,weight; I calls,method; } Row;
typedef struct { void *lock; U v1,v2; I used,capacity; Row rows[4096]; } Store;
extern Store state;
static void collect(GumInvocationContext *ctx, I method) {
    char *p=(char *)gum_invocation_context_get_nth_argument(ctx,0);
    U vt=*(U*)p;
    if(vt!=state.v1 && vt!=state.v2) return;
    if(!try_lock(&state.lock)) return;
    U control=(U)p, binding=*(U*)(p+56), stamp=tick();
    I update=(method==4), start=(I)((control>>4)^(binding>>6)^update)&4095, i;
    for(i=0;i<4096;i++) {
        Row *r=&state.rows[(start+i)&4095];
        if(!r->control || (r->control==control && r->binding==binding && (r->method==4)==update)) {
            if(!r->control){ r->first=stamp; r->control=control; r->binding=binding; state.used++; }
            r->last=stamp; r->clock=*(float*)(p+16); r->weight=*(float*)(p+20);
            r->calls++; r->method|=method; break;
        }
    }
    if(i==4096)state.capacity++;
    release_lock(&state.lock);
}
void sample(GumInvocationContext *ctx){collect(ctx,1);}
void partial(GumInvocationContext *ctx){collect(ctx,2);}
void update(GumInvocationContext *ctx){collect(ctx,4);}
I drain(Row *dst){
    I n=0,i;
    if(!try_lock(&state.lock))return 0;
    if(state.used)for(i=0;i<4096;i++){
        Row *r=&state.rows[i];
        if(r->control){
            Row *d=&dst[n++];
            d->control=r->control; d->binding=r->binding; d->first=r->first; d->last=r->last;
            d->clock=r->clock; d->weight=r->weight; d->calls=r->calls; d->method=r->method;
            r->control=0; r->calls=0; r->method=0;
        }
    }
    state.used=0;release_lock(&state.lock);return n;
}
