<script setup lang="ts">
import { ShieldCheck, ShieldAlert } from "lucide-vue-next";
import type { Row } from "../api";
import { label, date } from "../api";
import Status from "./Status.vue";
defineProps<{ result: Row }>();
const names: Record<string, string> = {
  artifact: "待验文件摘要",
  evidenceFiles: "本机证据文件完整性",
  signature: "发布声明签名",
  releaseAnchor: "链上发布与网络绑定",
  reviewedEvidence: "审核与扫描证据",
  historicalIdentity: "历史身份文档与密钥",
  currentIdentity: "当前身份状态",
  revocation: "发布撤销状态",
};
</script>
<template>
  <section class="verification-result">
    <div
      class="result-title"
      :class="{
        verified: ['VERIFIED', 'RECORD_VERIFIED'].includes(result.result),
      }"
    >
      <ShieldCheck
        v-if="['VERIFIED', 'RECORD_VERIFIED'].includes(result.result)"
        :size="38"
      /><ShieldAlert v-else :size="38" />
      <div>
        <h2>{{ label(result.result) }}</h2>
        <p>{{ date(result.checkedAt) }}</p>
      </div>
    </div>
    <div v-for="(state, key) in result.checks" :key="key" class="check-result">
      <span>{{ names[key] || key }}</span
      ><Status :value="state" />
    </div>
    <p class="help">{{ result.meaning }}</p>
    <p v-if="result.inputKind === 'SBOM'" class="help">
      此记录绑定的是上传的 SBOM 文档。核验该文档不等于核验其描述的软件安装包。
    </p>
  </section>
</template>
