//go:build simd && amd64

#include "textflag.h"

// func findHitBlocksAVX2(acc []byte, thr byte, blockIdx []int) int
TEXT ·findHitBlocksAVX2(SB), NOSPLIT, $0-64
	MOVQ acc_base+0(FP), SI
	MOVQ acc_len+8(FP), CX
	MOVQ blockIdx_base+32(FP), DI
	VPBROADCASTB thr+24(FP), Y4
	XORQ AX, AX
	XORQ DX, DX
	SUBQ $128, CX
	JL done

loop:
	CMPQ DX, CX
	JG done
	VMOVDQU 0(SI)(DX*1), Y0
	VMOVDQU 32(SI)(DX*1), Y1
	VMOVDQU 64(SI)(DX*1), Y2
	VMOVDQU 96(SI)(DX*1), Y3
	VPMAXUB Y0, Y1, Y0
	VPMAXUB Y2, Y3, Y2
	VPMAXUB Y0, Y2, Y0
	VPMAXUB Y0, Y4, Y1
	VPCMPEQB Y0, Y1, Y0
	VPMOVMSKB Y0, BX
	TESTL BX, BX
	JZ next
	MOVQ DX, (DI)(AX*8)
	INCQ AX

next:
	ADDQ $128, DX
	JMP loop

done:
	VZEROUPPER
	MOVQ AX, ret+56(FP)
	RET

// func sieveP2AVX2(acc []byte, r1 int, lp byte) int
// Processes floor(len(acc)/32)*32 bytes and returns the number of bytes processed.
TEXT ·sieveP2AVX2(SB), NOSPLIT, $0-48
	MOVQ acc_base+0(FP), SI
	MOVQ acc_len+8(FP), CX
	MOVQ r1+24(FP), DX
	MOVBLZX lp+32(FP), AX
	TESTQ DX, DX
	JZ even_pat
	SHLL $8, AX

even_pat:
	VMOVD AX, X0
	VPBROADCASTW X0, Y0
	XORQ DX, DX
	SUBQ $32, CX
	JL p2_done

p2_loop:
	CMPQ DX, CX
	JG p2_done
	VMOVDQU 0(SI)(DX*1), Y1
	VPADDB Y0, Y1, Y1
	VMOVDQU Y1, 0(SI)(DX*1)
	ADDQ $32, DX
	JMP p2_loop

p2_done:
	VZEROUPPER
	MOVQ DX, ret+40(FP)
	RET
