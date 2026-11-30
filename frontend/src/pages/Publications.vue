<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount } from "vue";
import { Send, RefreshCw, FileCheck2, Download } from "lucide-vue-next";
import { api, type Row, short, date } from "../api";
import { useApp } from "../context";
import Heading from "../components/Heading.vue";
import Table from "../components/Table.vue";
import Modal from "../components/Modal.vue";
import Status from "../components/Status.vue";
import VerificationResult from "../components/VerificationResult.vue";
const { user, notify, refresh, navigate } = useApp();
const rows = ref<Row[]>([]),
  result = ref<Row | null>(null),
  revoking = ref<Row | null>(null),
  reason = ref(""),
  busy = ref(false);
let timer: number | undefined;
async function load() {
  try {
    rows.value = await api("/publications");
  } catch (e) {
    notify((e as Error).message, true);
  }
}
async function verify(row: Row) {
  busy.value = true;
  try {
    result.value = await api("/publications/" + row.id + "/verify");
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
async function revoke() {
  busy.value = true;
  try {
    await api("/publications/" + revoking.value!.id + "/revoke", "POST", {
      reason: reason.value,
    });
    revoking.value = null;
    notify("撤销已提交，等待链上确认");
    load();
    refresh();
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
onMounted(() => {
  load();
  timer = window.setInterval(load, 6000);
});
onBeforeUnmount(() => clearInterval(timer));
</script>
<template>
  <Heading
    eyebrow="VERIFIABLE RELEASES"
    title="可信发布"
    description="发布绑定已审核的分析、原始文件摘要和签名时的身份密钥。"
    ><button class="secondary" @click="navigate('verification')">
      <FileCheck2 :size="17" />核验文件
    </button></Heading
  >
  <section class="panel">
    <Table
      :rows="rows"
      :columns="[
        { key: 'software_name', label: '发布的软件' },
        { key: 'state', label: '发布状态' },
        { key: 'artifact_hash', label: '文件 SHA-256' },
        { key: 'key_revision', label: '签名密钥版本' },
        { key: 'created', label: '发布时间' },
      ]"
      empty="还没有可信发布"
      ><template #cell-software_name="{ row }"
        ><div class="name-link">
          <span class="software-icon"><Send :size="20" /></span
          ><span
            ><strong>{{ row.software_name }}</strong
            ><small
              >{{ row.label }} ·
              {{ row.input_kind === "SBOM" ? "SBOM文档" : "软件包" }}</small
            ></span
          >
        </div></template
      ><template #cell-state="{ row }"
        ><Status
          :value="row.pending_operation ? 'PENDING' : row.state" /></template
      ><template #cell-artifact_hash="{ row }"
        ><code :title="row.artifact_hash">{{
          short(row.artifact_hash, 22)
        }}</code></template
      ><template #cell-created="{ row }">{{ date(row.created) }}</template
      ><template #actions="{ row }"
        ><button class="text-button" :disabled="busy" @click="verify(row)">
          核验记录</button
        ><a
          class="icon-button"
          :href="'/api/publications/' + row.id + '/evidence.zip'"
          aria-label="下载证据包"
          ><Download :size="17" /></a
        ><button
          v-if="
            row.owner === user?.id &&
            row.state === 'ACTIVE' &&
            !row.pending_operation
          "
          class="danger-ghost small"
          @click="
            revoking = row;
            reason = '';
          "
        >
          撤销
        </button></template
      ></Table
    >
  </section>
  <Modal v-if="result" title="发布记录核验" @close="result = null"
    ><VerificationResult :result="result" /></Modal
  ><Modal v-if="revoking" title="撤销可信发布" @close="revoking = null"
    ><form class="form-grid" @submit.prevent="revoke">
      <p>
        将撤销 {{ revoking.software_name }}
        {{ revoking.label }}。历史记录仍保留，核验结果会显示已撤销。
      </p>
      <label
        >撤销原因<textarea
          v-model="reason"
          required
          maxlength="500"
          rows="4"
          placeholder="请说明停止使用此发布版本的原因"
        ></textarea>
      </label>
      <div class="form-actions">
        <button type="button" class="secondary" @click="revoking = null">
          取消</button
        ><button class="danger" :disabled="busy">提交撤销</button>
      </div>
    </form></Modal
  >
</template>
