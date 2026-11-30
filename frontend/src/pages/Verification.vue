<script setup lang="ts">
import { ref, onMounted } from "vue";
import { Upload, FileCheck2, ShieldCheck } from "lucide-vue-next";
import { api, type Row } from "../api";
import { useApp } from "../context";
import Heading from "../components/Heading.vue";
import VerificationResult from "../components/VerificationResult.vue";
const { notify } = useApp();
const releases = ref<Row[]>([]),
  selected = ref(""),
  file = ref<File | null>(null),
  result = ref<Row | null>(null),
  busy = ref(false);
onMounted(async () => {
  try {
    releases.value = await api("/publications");
  } catch (e) {
    notify((e as Error).message, true);
  }
});
async function verify() {
  if (!selected.value || !file.value) {
    notify("请选择发布记录和待核验文件", true);
    return;
  }
  if (file.value.size > 32 * 1024 * 1024) {
    notify("待核验文件不能超过32MB", true);
    return;
  }
  busy.value = true;
  result.value = null;
  try {
    const form = new FormData();
    form.append("file", file.value);
    result.value = await api(
      "/publications/" + selected.value + "/verify",
      "POST",
      form,
    );
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <Heading
    eyebrow="VERIFY WITH EVIDENCE"
    title="文件核验"
    description="选择一份发布记录，核对手中的文件是否与链上证据一致。"
  />
  <div class="verify-layout">
    <section class="panel verify-form">
      <div class="verify-icon"><ShieldCheck :size="32" /></div>
      <h2>上传文件，逐项核查</h2>
      <p>核验摘要、签名、审核证据、历史密钥及当前撤销状态。</p>
      <form class="form-grid" @submit.prevent="verify">
        <label
          >可信发布记录<select v-model="selected" required>
            <option value="" disabled>请选择发布记录</option>
            <option v-for="r in releases" :key="r.id" :value="r.id">
              {{ r.software_name }} · {{ r.label }} · {{ r.input_kind }}
            </option>
          </select></label
        ><label class="file-zone"
          ><Upload :size="30" /><strong>{{
            file?.name || "选择待核验的原始文件"
          }}</strong
          ><span>文件需与发布时上传的 ZIP 或 SBOM 一致</span
          ><input
            type="file"
            required
            @change="
              file = ($event.target as HTMLInputElement).files?.[0] || null
            " /></label
        ><button class="primary full" :disabled="busy || !releases.length">
          <FileCheck2 :size="18" />{{ busy ? "正在核查链上证据…" : "开始核验" }}
        </button>
      </form>
    </section>
    <section class="panel verification-panel">
      <VerificationResult v-if="result" :result="result" />
      <div v-else class="verification-empty">
        <FileCheck2 :size="54" />
        <h2>等待你的核验</h2>
        <p>
          核验完成后，这里会逐项展示结果，<br />帮助你判断文件的来源与完整性。
        </p>
        <div class="check-preview">
          <span>文件摘要</span><span>历史签名</span><span>链上锚定</span
          ><span>撤销状态</span>
        </div>
      </div>
    </section>
  </div>
</template>
