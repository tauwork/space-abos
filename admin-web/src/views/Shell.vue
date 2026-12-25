<template>
  <el-container class="shell">
    <el-aside width="220px">
      <div class="brand">商办资产运营</div>
      <el-menu router :default-active="$route.path" background-color="#0f3d4c" text-color="#d7e6ea" active-text-color="#ffffff">
        <el-menu-item index="/">经营概览</el-menu-item>
        <el-menu-item index="/spaces">空间台账</el-menu-item>
        <el-menu-item index="/leads">招商线索</el-menu-item>
        <el-menu-item index="/customers">客户</el-menu-item>
        <el-menu-item index="/contracts">合同</el-menu-item>
        <el-menu-item index="/bills">账单收款</el-menu-item>
        <el-menu-item index="/bookings">预定订单</el-menu-item>
        <el-menu-item index="/services">服务申请</el-menu-item>
        <el-menu-item index="/works">报事工单</el-menu-item>
        <el-menu-item index="/sessions">AI 会话</el-menu-item>
        <el-menu-item index="/audit">审计日志</el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header>
        <span>{{ me.display_name }} · {{ me.role }}</span>
        <el-button text @click="logout">退出</el-button>
      </el-header>
      <el-main><router-view /></el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, setToken } from '../api'

const router = useRouter()
const me = ref({ display_name: '', role: '' })
onMounted(async () => {
  me.value = await api('/api/admin/v1/auth/me')
})
function logout() {
  setToken('')
  router.push('/login')
}
</script>

<style scoped>
.shell { min-height: 100vh; }
.el-aside { background: #0f3d4c; }
.brand { color: white; padding: 18px 16px; font-weight: 700; }
.el-header { display: flex; justify-content: space-between; align-items: center; background: white; }
</style>
