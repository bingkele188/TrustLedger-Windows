<script setup lang="ts">
import type { Row } from "../api";
defineProps<{
  rows: Row[];
  columns: { key: string; label: string }[];
  empty?: string;
}>();
</script>
<template>
  <div class="table-scroll">
    <table>
      <thead>
        <tr>
          <th v-for="c in columns" :key="c.key" scope="col">{{ c.label }}</th>
          <th v-if="$slots.actions" scope="col">
            <span class="sr-only">操作</span>
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(r, i) in rows" :key="r.id || i">
          <td v-for="c in columns" :key="c.key">
            <slot :name="'cell-' + c.key" :row="r">{{ r[c.key] ?? "—" }}</slot>
          </td>
          <td v-if="$slots.actions" class="row-actions">
            <slot name="actions" :row="r" />
          </td>
        </tr>
      </tbody>
    </table>
    <div v-if="!rows.length" class="empty">
      <span class="empty-mark">◇</span
      ><strong>{{ empty || "这里还没有记录" }}</strong>
      <p>完成相关操作后，真实记录会显示在这里。</p>
    </div>
  </div>
</template>
