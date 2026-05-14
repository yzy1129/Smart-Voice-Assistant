import {
  Bell,
  Cpu,
  Document,
  HomeFilled,
  Message as MessageIcon,
  Setting,
  User as UserIcon,
} from '@element-plus/icons-vue'

export const bottomNavigationItems = [
  {
    name: 'Introduction',
    path: '/',
    label: '首页',
    icon: HomeFilled,
  },
  {
    name: 'ChatView',
    path: '/chat',
    label: '聊天',
    icon: MessageIcon,
  },
  {
    name: 'KnowledgeBase',
    path: '/knowledge-base',
    label: '知识库',
    icon: Document,
  },
  {
    name: 'Reminders',
    path: '/reminders',
    label: '提醒',
    icon: Bell,
  },
  {
    name: 'UserCenter',
    path: '/user-center',
    label: '个人',
    icon: UserIcon,
  },
  {
    name: 'BotManager',
    path: '/bot-manager',
    label: '机器人',
    icon: Cpu,
  },
  {
    name: 'Settings',
    path: '/settings',
    label: '设置',
    icon: Setting,
  },
]
