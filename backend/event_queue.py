import queue
import threading
from typing import Any, Dict, List, Optional
from enum import Enum


class EventType(Enum):
    """事件类型枚举"""
    FILE_MODIFIED = "file_modified"
    KNOWLEDGE_UPDATED = "knowledge_updated"
    SNAPSHOT = "snapshot"
    PING = "ping"


class Event:
    """事件数据结构"""
    
    def __init__(self, event_type: EventType, data: Dict[str, Any], user_id: Optional[str] = None):
        """
        初始化事件
        
        Args:
            event_type: 事件类型
            data: 事件数据
            user_id: 用户ID（可选）
        """
        self.event_type = event_type
        self.data = data
        self.user_id = user_id
        self.timestamp = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "type": self.event_type.value,
            "data": self.data,
            "user_id": self.user_id
        }


class EventQueue:
    """事件队列管理器"""
    
    def __init__(self, max_size: int = 1000):
        """
        初始化事件队列
        
        Args:
            max_size: 队列最大大小
        """
        self._queue = queue.Queue(maxsize=max_size)
        self._lock = threading.Lock()
        self._event_count = 0

    def put(self, event: Event, block: bool = True, timeout: Optional[float] = None) -> bool:
        """
        添加事件到队列
        
        Args:
            event: 事件对象
            block: 是否阻塞
            timeout: 超时时间
            
        Returns:
            是否成功添加
        """
        try:
            self._queue.put(event, block=block, timeout=timeout)
            with self._lock:
                self._event_count += 1
            return True
        except queue.Full:
            return False

    def get(self, block: bool = True, timeout: Optional[float] = None) -> Optional[Event]:
        """
        从队列获取事件
        
        Args:
            block: 是否阻塞
            timeout: 超时时间
            
        Returns:
            事件对象，超时返回None
        """
        try:
            return self._queue.get(block=block, timeout=timeout)
        except queue.Empty:
            return None

    def get_by_user_id(self, user_id: str, block: bool = True, timeout: Optional[float] = None) -> Optional[Event]:
        """
        获取指定用户的事件
        
        Args:
            user_id: 用户ID
            block: 是否阻塞
            timeout: 超时时间
            
        Returns:
            匹配的事件对象
        """
        while True:
            event = self.get(block=block, timeout=timeout)
            if event is None:
                return None
            
            if event.user_id is None or event.user_id == user_id:
                return event
            
            self.put(event, block=False)

    def peek(self) -> Optional[Event]:
        """查看队列头部事件但不移除"""
        try:
            with self._lock:
                if not self._queue.empty():
                    return self._queue.queue[0]
                return None
        except Exception:
            return None

    def clear(self) -> None:
        """清空队列"""
        with self._lock:
            while not self._queue.empty():
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    break

    def size(self) -> int:
        """获取队列大小"""
        return self._queue.qsize()

    def is_empty(self) -> bool:
        """检查队列是否为空"""
        return self._queue.empty()

    def is_full(self) -> bool:
        """检查队列是否已满"""
        return self._queue.full()

    def get_event_count(self) -> int:
        """获取总事件计数"""
        with self._lock:
            return self._event_count
