import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import App from './App.vue'
import Projects from './pages/Projects.vue'
import ProjectDetail from './pages/ProjectDetail.vue'
import Planner from './pages/Planner.vue'
import MyTasks from './pages/MyTasks.vue'
import Integrations from './pages/Integrations.vue'
import Schedule from './pages/Schedule.vue'
import Checklists from './pages/Checklists.vue'
import Boards from './pages/Boards.vue'
import Marketing from './pages/Marketing.vue'
import SocialClients from './pages/SocialClients.vue'
import './styles.css'
import './operations.css'
const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', redirect: '/projects' },
    { path: '/projects', component: Projects },
    { path: '/projects/:id', component: ProjectDetail },
    { path: '/planner', component: Planner },
    { path: '/tasks', component: MyTasks },
    { path: '/integrations', component: Integrations },
    { path: '/schedule', component: Schedule },
    { path: '/appointments', component: Schedule },
    { path: '/checklists', component: Checklists },
    { path: '/boards', component: Boards },
    { path: '/marketing', component: Marketing },
    { path: '/social-clients', component: SocialClients },
    { path: '/:pathMatch(.*)*', redirect: '/projects' },
  ],
})
createApp(App).use(router).mount('#app')
