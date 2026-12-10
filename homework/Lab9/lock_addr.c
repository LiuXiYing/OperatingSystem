// OSTEP, chapter 32, section 32.3, "Enforce Lock Ordering by Lock Address" (lock_addr.c).
#include <stdio.h>
#include <unistd.h>
#include "common_threads.h"

pthread_mutex_t L1 = PTHREAD_MUTEX_INITIALIZER;
pthread_mutex_t L2 = PTHREAD_MUTEX_INITIALIZER;

const char *lock_name(pthread_mutex_t *m) {
    if (m == &L1) {
        return "L1";
    }
    return "L2";
}

void do_something(const char *who, pthread_mutex_t *m1, pthread_mutex_t *m2) {
    if (m1 > m2) { // grab in high-to-low address order
        Pthread_mutex_lock(m1);
        printf("%s: acquired %s (%p), waiting for %s (%p)\n",
               who, lock_name(m1), (void *)m1, lock_name(m2), (void *)m2);
        fflush(stdout);
        sleep(1);
        Pthread_mutex_lock(m2);
        printf("%s: acquired both %s and %s\n", who, lock_name(m1), lock_name(m2));
        Pthread_mutex_unlock(m2);
        Pthread_mutex_unlock(m1);
    } else {
        Pthread_mutex_lock(m2);
        printf("%s: acquired %s (%p), waiting for %s (%p)\n",
               who, lock_name(m2), (void *)m2, lock_name(m1), (void *)m1);
        fflush(stdout);
        sleep(1);
        Pthread_mutex_lock(m1);
        printf("%s: acquired both %s and %s\n", who, lock_name(m2), lock_name(m1));
        Pthread_mutex_unlock(m1);
        Pthread_mutex_unlock(m2);
    }
}

void *thread1(void *arg) {
    do_something("T1", &L1, &L2);
    return NULL;
}

void *thread2(void *arg) {
    do_something("T2", &L2, &L1);
    return NULL;
}

int main(void) {
    pthread_t p1, p2;
    printf("main: begin (&L1 = %p, &L2 = %p)\n", (void *)&L1, (void *)&L2);
    fflush(stdout);
    Pthread_create(&p1, NULL, thread1, NULL);
    Pthread_create(&p2, NULL, thread2, NULL);
    Pthread_join(p1, NULL);
    Pthread_join(p2, NULL);
    printf("main: done\n");
    return 0;
}
