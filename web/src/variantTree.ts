import { reactive, ref } from 'vue';
import type { Variant } from '@/variantsData';
import { VARIANTS } from '@/variantsData';

/**
 * Interactive state of the tree a variant is rendered in, shared by every node.
 */
export interface VariantTreeState {
  /**
   * Ids of expanded nodes.
   */
  open: Set<string>;
  /**
   * Id of the node whose details drawer is open (Detailed mode only), if any.
   */
  inspected: string | null;
  /**
   * Language family filter key, or 'all'.
   */
  filter: string;
  toggle: (id: string) => void;
  inspect: (id: string) => void;
}

/**
 * Language-family filter of the Langs page ('all' or a family key), shared with the toolbar chips.
 */
export const familyFilter = ref('all');

function collect(n: Variant, pick: (n: Variant) => boolean, out: string[] = []): string[] {
  if (pick(n)) out.push(n.id);
  for (const c of n.children ?? []) collect(c, pick, out);
  return out;
}

/**
 * Tree state for one nested Variants page. `preset` 'types' opens the root and the shared branches
 * (runtime lists stay collapsed); 'langs' opens every node.
 */
export function createVariantTree(preset: 'types' | 'langs'): VariantTreeState {
  const open = reactive(new Set<string>());
  const state = reactive<VariantTreeState>({
    open,
    inspected: null,
    filter: 'all',
    toggle(id) {
      if (open.has(id)) open.delete(id);
      else open.add(id);
    },
    inspect(id) {
      state.inspected = state.inspected === id ? null : id;
    },
  });

  function apply() {
    const f = preset === 'langs' ? familyFilter.value : 'all';
    state.filter = f;
    open.clear();
    if (preset === 'langs' || f !== 'all') {
      // Langs, or a family filter, expands everything under the visible nodes.
      for (const id of collect(VARIANTS, () => true)) open.add(id);
    } else {
      open.add(VARIANTS.id);
      for (const id of collect(VARIANTS, (n) => n.kind === 'group')) open.add(id);
    }
  }
  apply();
  return state;
}
