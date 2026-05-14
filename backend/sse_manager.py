import json
import threading
import time
from typing import Dict, List, Optional, Set, Callable
from queue import Queue
from event_queue import EventQueue, Event, EventType


class SSEManager:
    """SSE连接管理器"""
    
    def __init__(self, event_queue: EventQueue):
        """
        初始化SSE管理器
        
        Args:
            event_queue: 事件队列
        """
        self._event_queue = event_queue
        self._clients: Dict[str, Set[str]] = {}
        self._client_queues: Dict[str, Queue] = {}
        self._lock = threading.Lock()
        self._is_running = False
        self._dispatcher_thread: Optional[threading.Thread] = None

    def start(self) -> None:
        """启动SSE管理器"""
        if self._is_running:
            return
        
        self._is_running = True
        self._dispatcher_thread = threading.Thread(target=self._dispatch_events, daemon=True)
        self._dispatcher_thread.start()

    def stop(self) -> None:
        """停止SSE管理器"""
        if not self._is_running:
            return
        
        self._is_running = False
        
        if self._dispatcher_thread:
            self._dispatcher_thread.join(timeout=2.0)
            self._dispatcher_thread = None
        
        with self._lock:
            self._clients.clear()
            self._client_queues.clear()

    def register_client(self, client_id: str, user_id: str) -> Queue:
        """
        注册新的SSE客户端
        
        Args:
            client_id: 客户端唯一标识
            user_id: 用户ID
            
        Returns:
            客户端专用队列
        """
        with self._lock:
            if user_id not in self._clients:
                self._clients[user_id] = set()
            
            self._clients[user_id].add(client_id)
            
            if client_id not in self._client_queues:
                self._client_queues[client_id] = Queue(maxsize=100)
            
            return self._client_queues[client_id]

    def unregister_client(self, client_id: str, user_id: str) -> None:
        """
        注销SSE客户端
        
        Args:
            client_id: 客户端唯一标识
            user_id: 用户ID
        """
        with self._lock:
            if user_id in self._clients:
                self._clients[user_id].discard(client_id)
                if not self._clients[user_id]:
                    del self._clients[user_id]
            
            if client_id in self._client_queues:
                del self._client_queues[client_id]

    def get_client_queue(self, client_id: str) -> Optional[Queue]:
        """
        获取客户端队列
        
        Args:
            client_id: 客户端唯一标识
            
        Returns:
            客户端队列，不存在返回None
        """
        with self._lock:
            return self._client_queues.get(client_id)

    def push_event(self, event: Event) -> None:
        """
        推送事件到队列
        
        Args:
            event: 事件对象
        """
        self._event_queue.put(event)

    def _dispatch_events(self) -> None:
        """事件分发线程"""
        while self._is_running:
            event = self._event_queue.get(block=True, timeout=1.0)
            
            if event is None:
                continue
            
            self._dispatch_to_clients(event)

    def _dispatch_to_clients(self, event: Event) -> None:
        """
        分发事件到客户端
        
        Args:
            event: 事件对象
        """
        target_user_id = event.user_id
        
        with self._lock:
            if target_user_id is None:
                clients_to_notify = set()
                for user_clients in self._clients.values():
                    clients_to_notify.update(user_clients)
            elif target_user_id not in self._clients:
                return
            else:
                clients_to_notify = self._clients.get(target_user_id, set()).copy()
        
        for client_id in clients_to_notify:
            client_queue = self.get_client_queue(client_id)
            if client_queue:
                try:
                    client_queue.put_nowait(event)
                except Exception:
                    pass

    def generate_sse_data(self, event: Event) -> str:
        """
        生成SSE格式数据
        
        Args:
            event: 事件对象
            
        Returns:
            SSE格式字符串
        """
        event_name = event.event_type.value
        data = event.data
        
        if event_name == EventType.PING.value:
            return "event: ping\ndata: {}\n\n"
        
        payload = json.dumps(data, ensure_ascii=False)
        return f"event: {event_name}\ndata: {payload}\n\n"

    def create_ping_event(self) -> Event:
        """创建心跳事件"""
        return Event(EventType.PING, {})

    def get_client_count(self, user_id: Optional[str] = None) -> int:
        """
        获取客户端数量
        
        Args:
            user_id: 用户ID，为None时返回总客户端数
            
        Returns:
            客户端数量
        """
        with self._lock:
            if user_id:
                return len(self._clients.get(user_id, set()))
            return sum(len(clients) for clients in self._clients.values())

    def is_running(self) -> bool:
        """检查管理器是否正在运行"""
        return self._is_running
