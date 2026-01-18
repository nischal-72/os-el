CC = gcc
CFLAGS = -std=c11 -O2 -Wall -Wextra -g -Iinclude
LDFLAGS = -lm

SRC_DIR = src
INC_DIR = include
OBJ_DIR = build
BIN_DIR = bin

SOURCES = $(wildcard $(SRC_DIR)/*.c)
OBJECTS = $(patsubst $(SRC_DIR)/%.c, $(OBJ_DIR)/%.o, $(SOURCES))
TARGET = $(BIN_DIR)/simulator

.PHONY: all clean run setup

all: setup $(TARGET)

setup:
	@mkdir -p $(OBJ_DIR) $(BIN_DIR) $(SRC_DIR) $(INC_DIR)

$(TARGET): $(OBJECTS)
	$(CC) $(CFLAGS) $^ -o $@ $(LDFLAGS)

$(OBJ_DIR)/%.o: $(SRC_DIR)/%.c
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -rf $(OBJ_DIR) $(BIN_DIR)

# Example run
run: all
	./bin/simulator --mode AMMWCS --workload mixed --duration 1000 --outdir logs/test_run
