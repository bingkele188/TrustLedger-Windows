<script setup lang="ts">
import { label, positive, negative } from "../api";
defineProps<{ value: any }>();
</script>
<template>
  <span class="status" :class="{ good: positive(value), bad: negative(value) }"
    ><i></i>{{ label(value) }}</span
  >
</template>
