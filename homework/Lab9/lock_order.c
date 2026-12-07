// OSTEP, chapter 32, section 32.3 (lock_order.c).
#include <stdio.h>
#include <unistd.h>
#include "common_threads.h"

pthread_mutex_t L1 = PTHREAD_MUTEX_INITIALIZER;
pthread_mutex_t L2 = PTHREAD_MUTEX_INITIALIZER;

void *thread1(void *arg) {
    Pthread_mutex_lock(&L1);
    printf("T1: acquired L1, waiting for L2\n");
    fflush(stdout);
    sleep(1);
    Pthread_mutex_lock(&L2);
    printf("T1: acquired both L1 and L2\n");
    Pthread_mutex_unlock(&L2);
    Pthread_mutex_unlock(&L1);
    return NULL;
}

void *thread2(void *arg) {
    Pthread_mutex_lock(&L1);
    printf("T2: acquired L1, waiting for L2\n");
    fflush(stdout);
    sleep(1);
    Pthread_mutex_lock(&L2);
    printf("T2: acquired both L1 and L2\n");
    Pthread_mutex_unlock(&L2);
    Pthread_mutex_unlock(&L1);
    return NULL;
}

int main(void) {
    pthread_t p1, p2;
    printf("main: begin\n");
    fflush(stdout);
    Pthread_create(&p1, NULL, thread1, NULL);
    Pthread_create(&p2, NULL, thread2, NULL);
    Pthread_join(p1, NULL);
    Pthread_join(p2, NULL);
    printf("main: done\n");
    return 0;
}
