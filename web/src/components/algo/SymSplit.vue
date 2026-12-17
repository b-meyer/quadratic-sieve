<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{ digits: number; qr: boolean }>();
// a d-digit number shown as a row of cells (capped so the bar stays readable)
const cells = computed(() => Math.min(props.digits, 50));
</script>

<template>
  <div class="sym">
    <div class="shead">Symbolic difference of squares at {{ digits }} digits</div>
    <div class="flow">
      <div class="node">
        <div class="nt">null space</div>
        <div class="nb mono">k vectors</div>
        <div class="ns">basis of recipes</div>
      </div>
      <div class="arr">→</div>
      <div class="node wide">
        <div class="nt">2<sup>k</sup> − 1 recipes</div>
        <div class="recipes">
          <span v-for="i in 7" :key="i" class="rc" :class="{ triv: i % 2 === 1 }"></span>
          <span class="more mono">…</span>
        </div>
        <div class="ns">XOR any subset of the k vectors</div>
      </div>
      <div class="arr">→</div>
      <div class="node wide">
        <div class="nt">each gives a {{ digits }}-digit pair</div>
        <div class="xy">
          <div class="lab mono">X</div><div class="bar"><i v-for="c in cells" :key="'x' + c"></i></div>
        </div>
        <div class="xy">
          <div class="lab mono">Y</div><div class="bar"><i v-for="c in cells" :key="'y' + c"></i></div>
        </div>
        <div class="cong mono">X² ≡ Y² (mod N)</div>
      </div>
    </div>
    <div class="split">
      <div class="half triv"><b>≈ 50%</b> trivial: X ≡ ±Y → gcd is 1 or N</div>
      <div class="half win"><b>≈ 50%</b> non-trivial: gcd(X − Y, N) is a real factor</div>
    </div>
    <div class="note">
      With <span class="mono">k</span> independent vectors the chance that <i>every</i> recipe is trivial is about <b class="mono">2<sup>−k</sup></b>, so a small margin of extra relations makes success all but certain.
      The finishing step — <span class="mono">gcd(X − Y, N)</span> — is Euclid's algorithm: <b>O(log N)</b>, a few microseconds even on a {{ digits }}-digit N, however huge the matrix that produced X and Y.
    </div>
  </div>
</template>

<style scoped>
.sym { border: 1px solid var(--border-soft); border-radius: 14px; padding: 14px 16px; background: var(--bg-elev); }
.shead { font-size: 13px; font-weight: 600; margin-bottom: 12px; }
.flow { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.node { border: 1px solid var(--border-soft); border-radius: 12px; padding: 10px 14px; background: var(--panel); display: flex; flex-direction: column; gap: 5px; min-width: 120px; }
.node.wide { flex: 1 1 180px; }
.nt { font-size: 12.5px; font-weight: 650; }
.nb { font-size: 18px; color: var(--accent); }
.ns { font-size: 10.5px; color: var(--text-faint); }
.arr { color: var(--text-faint); font-size: 18px; }
.recipes { display: flex; gap: 4px; align-items: center; flex-wrap: wrap; }
.rc { width: 16px; height: 16px; border-radius: 4px; background: var(--pass); }
.rc.triv { background: var(--xfail); opacity: .7; }
.more { color: var(--text-faint); }
.xy { display: flex; align-items: center; gap: 8px; }
.lab { width: 14px; color: var(--text-dim); font-size: 12px; }
.bar { display: flex; gap: 1px; flex-wrap: wrap; }
.bar i { width: 7px; height: 12px; background: var(--accent-soft); border: 1px solid var(--accent); border-radius: 1px; }
.cong { margin-top: 4px; font-size: 12px; color: var(--text); }
.split { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 12px; }
@media (max-width: 600px) { .split { grid-template-columns: 1fr; } }
.half { border-radius: 10px; padding: 9px 13px; font-size: 12px; color: var(--text-dim); }
.half b { color: var(--text); }
.half.triv { background: var(--xfail-bg); }
.half.win { background: var(--pass-bg); }
.note { font-size: 12px; color: var(--text-dim); line-height: 1.6; margin-top: 12px; }
.note b { color: var(--text); }
</style>
