<script setup lang="ts">
import { ref, onMounted } from "vue";
import { Plus, Users, UserRoundPlus } from "lucide-vue-next";
import { api, type Row, label, date, short } from "../api";
import { useApp } from "../context";
import Heading from "../components/Heading.vue";
import Table from "../components/Table.vue";
import Modal from "../components/Modal.vue";
import Status from "../components/Status.vue";
const { user, notify } = useApp();
const rows = ref<Row[]>([]),
  open = ref(false),
  busy = ref(false),
  error = ref(""),
  form = ref({ username: "", password: "", role: "REVIEWER" });
async function load() {
  try {
    rows.value = await api("/users");
  } catch (e) {
    notify((e as Error).message, true);
  }
}
async function create() {
  busy.value = true;
  error.value = "";
  try {
    await api("/users", "POST", form.value);
    open.value = false;
    form.value = { username: "", password: "", role: "REVIEWER" };
    notify("成员已创建，链上权限正在确认");
    load();
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
onMounted(load);
</script>
<template>
  <Heading
    eyebrow="ORGANIZATION MEMBERS"
    title="组织成员"
    description="由不同账户承担发布与审核职责，权限同时在应用与合约中检查。"
    ><button class="primary" @click="open = true">
      <UserRoundPlus :size="18" />添加成员
    </button></Heading
  >
  <div class="role-cards">
    <article
      v-for="[name, description] in [
        ['管理员', '管理组织成员、平台任务与业务操作'],
        ['发布者', '登记软件、上传分析、签名发布'],
        ['审核者', '核对同组织其他人的扫描证据'],
        ['查看者', '查看软件、下载报告并核验文件'],
      ]"
      :key="name"
    >
      <Users :size="21" /><strong>{{ name }}</strong>
      <p>{{ description }}</p>
    </article>
  </div>
  <section class="panel">
    <Table
      :rows="rows"
      :columns="[
        { key: 'username', label: '成员账户' },
        { key: 'role', label: '角色' },
        { key: 'chain_status', label: '链上权限' },
        { key: 'address', label: '交易签名地址' },
        { key: 'created', label: '创建时间' },
      ]"
      ><template #cell-username="{ row }"
        ><strong>{{ row.username }}</strong
        ><span v-if="row.id === user?.id" class="soft-tag me"
          >我</span
        ></template
      ><template #cell-role="{ row }">{{ label(row.role) }}</template
      ><template #cell-chain_status="{ row }"
        ><Status :value="row.chain_status" /></template
      ><template #cell-address="{ row }"
        ><code :title="row.address">{{
          short(row.address, 30)
        }}</code></template
      ><template #cell-created="{ row }">{{
        date(row.created)
      }}</template></Table
    >
  </section>
  <Modal v-if="open" title="添加组织成员" @close="open = false"
    ><form class="form-grid" @submit.prevent="create">
      <label
        >用户名<input
          v-model="form.username"
          required
          pattern="[a-zA-Z0-9_-]{3,48}"
          autocomplete="off"
          placeholder="3—48位字母、数字或下划线" /></label
      ><label
        >初始密码<input
          v-model="form.password"
          type="password"
          required
          minlength="10"
          maxlength="128"
          autocomplete="new-password"
          placeholder="至少10位" /></label
      ><label
        >角色<select v-model="form.role">
          <option value="REVIEWER">审核者</option>
          <option value="PUBLISHER">发布者</option>
          <option value="READER">查看者</option>
          <option value="ADMIN">管理员</option>
        </select></label
      >
      <p class="help">
        成员使用独立的交易签名账户。发布者与审核者必须是不同账户。
      </p>
      <p v-if="error" class="error">{{ error }}</p>
      <div class="form-actions">
        <button class="secondary" type="button" @click="open = false">
          取消</button
        ><button class="primary" :disabled="busy">
          {{ busy ? "创建中…" : "创建并授权" }}
        </button>
      </div>
    </form></Modal
  >
</template>
