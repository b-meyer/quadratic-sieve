# QSP — Native C17 Implementation (Spec v3)

Zero-dependency C17 implementation of Quadratic Sieve Spec v3 (SIQS + 1LP + Phase 3 `uint8_t` byte sieve and small-prime skipping) with 100% 7-counter parity against Python, C#, and Rust.

## Build & Test

```bash
make          # builds bin/qsp-cli (gcc -std=c17 -O3 -flto -Wall -Wextra -Werror)
make test     # builds and runs unit test suite
```

## Usage

```bash
./bin/qsp-cli 100000000000000000039000000000000000019
./bin/qsp-cli --batch < inputs.txt
./bin/qsp-cli --version
```
