import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import RetestWorkbenchView from '@/views/RetestWorkbenchView.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/retest', name: 'retest', component: RetestWorkbenchView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
