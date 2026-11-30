<script setup lang="ts">
import { ref, onMounted } from "vue";
import {
  Fingerprint,
  RefreshCw,
  KeyRound,
  FilePenLine,
  Copy,
  Power,
} from "lucide-vue-next";
import { api, type Row, label, short, date } from "../api";
import { useApp } from "../context";
import Heading from "../components/Heading.vue";
import Table from "../components/Table.vue";
import Modal from "../components/Modal.vue";
import Status from "../components/Status.vue";
const { user, notify, refresh } = useApp();
const rows = ref<Row[]>([]),
  detail = ref<Row | null>(null),
  resolution = ref<Row | null>(null),
  change = ref(""),
  description = ref(""),
  busy = ref(false),
  error = ref("");
async function load() {
  try {
    rows.value = await api("/identities");
  } catch (e) {
    notify((e as Error).message, true);
  }
}
async function open(row: Row) {
  try {
    detail.value = await api("/identities/" + row.id);
    resolution.value = await api(
      "/identities/resolve?did=" + encodeURIComponent(row.did),
    );
  } catch (e) {
    notify((e as Error).message, true);
  }
}
function edit(action: string) {
  change.value = action;
  description.value = detail.value?.document?.description || "";
  error.value = "";
}
async function submit() {
  busy.value = true;
  error.value = "";
  try {
    await api("/identities/" + detail.value!.id + "/" + change.value, "POST", {
      revision: detail.value!.revision,
      description: description.value,
    });
    change.value = "";
    detail.value = null;
    notify("身份变更已提交，等待链上确认");
    await load();
    refresh();
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text);
    notify("DID 已复制");
  } catch {
    notify("复制失败，请选择文本后复制", true);
  }
}
onMounted(load);
</script>
<template>
  <Heading
    eyebrow="DECENTRALIZED IDENTITY"
    title="数字身份"
    description="解析身份文档，管理密钥轮换与不可覆盖的修订历史。"
    ><button class="secondary" @click="load">
      <RefreshCw :size="17" />刷新身份
    </button></Heading
  >
  <section class="panel">
    <Table
      :rows="rows"
      :columns="[
        { key: 'did', label: '分布式数字身份' },
        { key: 'kind', label: '类型' },
        { key: 'state', label: '当前状态' },
        { key: 'revision', label: '文档版本' },
        { key: 'key_revision', label: '密钥版本' },
      ]"
      ><template #cell-did="{ row }"
        ><button class="name-link" @click="open(row)">
          <span class="software-icon"><Fingerprint :size="20" /></span
          ><span
            ><strong>{{ row.name || "组织控制者身份" }}</strong
            ><small class="mono">{{ short(row.did, 42) }}</small></span
          >
        </button></template
      ><template #cell-kind="{ row }">{{ label(row.kind) }}</template
      ><template #cell-state="{ row }"
        ><Status
          :value="row.pending_operation ? 'PENDING' : row.state" /></template
      ><template #actions="{ row }"
        ><button class="text-button" @click="open(row)">
          解析文档
        </button></template
      ></Table
    >
  </section>
  <div class="info-strip">
    <KeyRound :size="20" />
    <p>
      身份密钥与发送交易的账户分开保存。轮换需要旧密钥授权和新密钥持有证明，历史发布仍使用对应的历史密钥核验。
    </p>
  </div>
  <Modal
    v-if="detail"
    title="数字身份详情"
    wide
    @close="
      detail = null;
      resolution = null;
    "
    ><div class="section-title">
      <Status :value="detail.state" /><button
        class="text-button"
        @click="copy(detail.did)"
      >
        <Copy :size="16" />复制 DID
      </button>
    </div>
    <p class="mono wrap did-text">{{ detail.did }}</p>
    <p class="help" v-if="detail.ledgerEvidence?.authority">
      身份账本：{{ detail.ledgerEvidence.authority }} · 通道 {{ detail.ledgerEvidence.channel }}
      <span v-if="detail.ledgerEvidence.importedFromFisco"> · 原 FISCO 身份已核对迁入</span>
    </p>
    <p class="mono wrap help" v-if="detail.ledgerEvidence?.transactionId">Fabric 交易：{{ detail.ledgerEvidence.transactionId }}</p>
    <div class="check-result">
      <span>链上文档核对</span
      ><Status
        :value="
          resolution?.didDocumentMetadata?.chainVerification === 'MATCH'
            ? 'PASS'
            : resolution?.didResolutionMetadata?.chainVerification === 'MISMATCH'
              ? 'FAIL'
              : 'UNKNOWN'
        "
      />
    </div>
    <div
      v-if="
        detail.owner === user?.id &&
        detail.state === 'ACTIVE' &&
        !detail.pending_operation
      "
      class="button-row"
    >
      <button class="secondary" @click="edit('document')">
        <FilePenLine :size="17" />更新文档</button
      ><button class="secondary" @click="edit('rotate')">
        <KeyRound :size="17" />轮换密钥</button
      ><button class="danger-ghost" @click="edit('deactivate')">
        <Power :size="17" />停用身份
      </button>
    </div>
    <div v-if="change" class="edit-box">
      <h3>
        {{
          change === "rotate"
            ? "轮换身份声明密钥"
            : change === "deactivate"
              ? "停用此数字身份"
              : "更新身份说明"
        }}
      </h3>
      <p v-if="change === 'deactivate'" class="help">
        停用后不能恢复，也不能继续发布新版本。已有历史证据仍保留。
      </p>
      <form @submit.prevent="submit">
        <label v-if="change !== 'deactivate'"
          >身份说明<textarea
            v-model="description"
            maxlength="500"
            rows="3"
          ></textarea>
        </label>
        <p v-if="error" class="error">{{ error }}</p>
        <div class="form-actions">
          <button type="button" class="secondary" @click="change = ''">
            取消</button
          ><button
            :class="change === 'deactivate' ? 'danger' : 'primary'"
            :disabled="busy"
          >
            {{ busy ? "提交中…" : "确认提交" }}
          </button>
        </div>
      </form>
    </div>
    <h3>当前 DID 文档</h3>
    <pre class="code-view">{{ JSON.stringify(detail.document, null, 2) }}</pre>
    <h3>修订历史</h3>
    <Table
      :rows="detail.history"
      :columns="[
        { key: 'revision', label: '文档版本' },
        { key: 'key_revision', label: '密钥版本' },
        { key: 'document_hash', label: '文档摘要' },
        { key: 'state', label: '链上确认' },
      ]"
      ><template #cell-document_hash="{ row }"
        ><span class="mono" :title="row.document_hash">{{
          short(row.document_hash, 28)
        }}</span></template
      ><template #cell-state="{ row }"
        ><Status :value="row.state" /></template></Table
  ></Modal>
</template>
