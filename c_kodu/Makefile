# BIL4016 Paralel Bilgisayarlar - Odev 1
# Master derleme dosyasi

CC      = gcc
MPICC   = mpicc
CFLAGS  = -O2 -Wall

all: matris_carpim_mpi matris_carpim_seri

matris_carpim_mpi: matris_carpim_mpi.c
	$(MPICC) $(CFLAGS) -o $@ $<

matris_carpim_seri: matris_carpim_seri.c
	$(CC) $(CFLAGS) -o $@ $<

clean:
	rm -f matris_carpim_mpi matris_carpim_seri

.PHONY: all clean
