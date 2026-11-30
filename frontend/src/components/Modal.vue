<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, nextTick } from "vue";
import { X } from "lucide-vue-next";
defineProps<{ title: string; wide?: boolean }>();
const emit = defineEmits<{ close: [] }>();
const box = ref<HTMLElement>();
let previous: HTMLElement | null = null;
function key(e: KeyboardEvent) {
  if (e.key === "Escape") emit("close");
  if (e.key === "Tab" && box.value) {
    const items = Array.from(
      box.value.querySelectorAll<HTMLElement>(
        "button,input,select,textarea,a[href]",
      ),
    ).filter((e) => !e.hasAttribute("disabled"));
    const first = items[0],
      last = items[items.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last?.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first?.focus();
    }
  }
}
onMounted(async () => {
  previous = document.activeElement as HTMLElement;
  document.body.style.overflow = "hidden";
  window.addEventListener("keydown", key);
  await nextTick();
  const initial =
    box.value?.querySelector<HTMLElement>("[autofocus]") ||
    box.value?.querySelector<HTMLElement>("input,select,textarea,button");
  initial?.focus();
});
onBeforeUnmount(() => {
  document.body.style.overflow = "";
  window.removeEventListener("keydown", key);
  previous?.focus();
});
</script>
<template>
  <Teleport to="body"
    ><div class="modal-cover" @mousedown.self="emit('close')">
      <section
        ref="box"
        class="modal"
        :class="{ wide }"
        role="dialog"
        aria-modal="true"
        :aria-label="title"
      >
        <header>
          <h2>{{ title }}</h2>
          <button
            class="icon-button"
            aria-label="关闭弹窗"
            @click="emit('close')"
          >
            <X :size="20" />
          </button>
        </header>
        <div class="modal-content"><slot /></div>
      </section></div
  ></Teleport>
</template>
