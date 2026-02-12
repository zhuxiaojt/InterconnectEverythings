import socket
from tkinter import *
from tkinter import ttk,messagebox,filedialog
import random
import hashlib
import threading
import os
import json
import time

your_ip=socket.gethostbyname(socket.gethostname())
nowpassword=""
def hash(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest()+hashlib.sha256(text.encode("utf-8")).hexdigest()
def search_prot():
    Tsocket=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    Tsocket.bind(("localhost",0))
    port=Tsocket.getsockname()[1]
    Tsocket.close()
    return port
def update_password():
    global nowpassword
    password_label.config(text="连接密码: 刷新中...")
    abcs=["a","b","c","d","e","f","g","h","i","j","k","l","m","n","o","p","q","r","s","t","u","v","w","x","y","z",'A','B','C','D','E','F','G','H','I','J','K','L','M','N','O','P','Q','R','S','T','U','V','W','X','Y','Z','0','1','2','3','4','5','6','7','8','9']
    nowpassword=""
    for i in range(8):
        nowpassword+=abcs[random.randint(0,len(abcs)-1)]
    password_label.config(text="你的密码: "+nowpassword)

def connect():
    """主动连接其他设备"""
    global connection_status
    connect_addr=connect_ip_entry.get()
    connect_password=connect_password_entry.get()
    if connect_addr=="" or connect_password=="":
        messagebox.showerror("错误","请输入连接地址和连接密码")
        return
    
    try:
        # 解析IP:端口格式
        if ':' in connect_addr:
            connect_ip, port = connect_addr.split(':', 1)
            port = int(port)
        else:
            messagebox.showerror("错误","连接地址格式错误，请使用 IP:端口 格式")
            return
        
        # 创建新的socket用于连接
        client_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_sock.connect((connect_ip, port))
        client_sock.send(hash(connect_password).encode("utf-8"))
        data=client_sock.recv(1024)
        if data.decode("utf-8")=="ConnectOK":
            messagebox.showinfo("连接成功","已连接到 "+connect_addr)
            connection_status = f"已连接到 {connect_addr}"
            update_status_label()
            # 启动线程处理连接
            client_thread = threading.Thread(target=handle_client, args=(client_sock, (connect_ip, port)), daemon=True)
            client_thread.start()
            # 切换到操作页
            show_page("operation")
        else:
            messagebox.showerror("错误","连接密码错误")
            client_sock.close()
            return
    except Exception as e:
        messagebox.showerror("错误",f"连接失败: {str(e)}")
        return

def disconnect():
    """断开所有连接"""
    global connection_status, connected_clients
    
    if not connected_clients:
        messagebox.showinfo("提示","当前没有连接的设备")
        return
    
    # 关闭所有连接
    for conn, addr in connected_clients:
        try:
            conn.close()
        except Exception as e:
            print(f"关闭连接失败到 {addr}: {str(e)}")
    
    # 清空连接列表
    connected_clients.clear()
    
    # 更新状态
    connection_status = "未连接"
    update_status_label()
    
    # 切换回主页
    show_page("main")
    
    messagebox.showinfo("成功","已断开所有连接")

# 消息类型常量
MESSAGE_TYPE_TEXT = 1      # 文本消息
MESSAGE_TYPE_FILE = 2      # 文件传输
MESSAGE_TYPE_CLIPBOARD = 3 # 剪贴板内容
MESSAGE_TYPE_PROGRESS = 4  # 传输进度
MESSAGE_TYPE_HEARTBEAT = 5 # 心跳包
MESSAGE_TYPE_FILE_INFO = 6 # 文件信息

# 全局变量
connected_clients = []
connection_status = "未连接"
# 文件传输相关全局变量
file_transfer_in_progress = False
file_transfer_queue = []
default_save_dir = os.path.expanduser("~/Downloads")
if not os.path.exists(default_save_dir):
    default_save_dir = os.getcwd()

# 文件传输状态
file_transfer_status = {}

# 剪贴板共享相关全局变量
clipboard_sync_enabled = True
last_clipboard_content = ""
clipboard_listener_running = False

# 消息提示相关全局变量
message_enabled = False

# 文件传输缓冲区
file_transfer_buffers = {}

# 处理二进制文件数据
def handle_binary_file(conn, data):
    """处理二进制文件数据"""
    try:
        # 检查是否已有缓冲区
        if conn not in file_transfer_buffers:
            # 查找对应的文件信息
            for item in file_transfer_queue:
                if item[0] == conn:
                    file_info = item[1]
                    file_transfer_queue.remove(item)
                    # 初始化文件缓冲区
                    file_transfer_buffers[conn] = {
                        "file_info": file_info,
                        "data": b"",
                        "received_bytes": 0,
                        "total_bytes": file_info["size"]
                    }
                    break
        
        # 添加数据到缓冲区
        if conn in file_transfer_buffers:
            file_transfer_buffers[conn]["data"] += data
            file_transfer_buffers[conn]["received_bytes"] += len(data)
            
            # 检查是否接收完成
            if file_transfer_buffers[conn]["received_bytes"] >= file_transfer_buffers[conn]["total_bytes"]:
                file_info = file_transfer_buffers[conn]["file_info"]
                # 接收文件
                receive_file(file_info, file_transfer_buffers[conn]["data"])
                # 清理缓冲区
                del file_transfer_buffers[conn]
    except Exception as e:
        if message_enabled:
            messagebox.showerror("错误",f"处理文件数据错误: {str(e)}")
        print(f"处理文件数据错误: {str(e)}")
        # 清理缓冲区
        if conn in file_transfer_buffers:
            del file_transfer_buffers[conn]

def wait_connect():
    """等待并处理新连接"""
    while True:
        try:
            conn,addr=sock.accept()
            # 验证密码
            data=conn.recv(1024)
            if data.decode("utf-8")==hash(nowpassword):
                messagebox.showinfo("连接成功","已连接到 "+addr[0]+":"+str(addr[1]))
                conn.send("ConnectOK".encode("utf-8"))
                # 启动新线程处理连接
                client_thread = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
                client_thread.start()
            else:
                conn.send("ConnectError".encode("utf-8"))
                conn.close()
        except Exception as e:
            print(f"等待连接错误: {str(e)}")

# 消息序列化函数
def serialize_message(msg_type, content):
    """
    序列化消息
    格式: [消息类型:4字节][内容长度:4字节][内容]
    """
    # 转换消息类型和内容长度为4字节的大端序字节流
    type_bytes = msg_type.to_bytes(4, byteorder='big')
    content_bytes = content.encode('utf-8') if isinstance(content, str) else content
    length_bytes = len(content_bytes).to_bytes(4, byteorder='big')
    return type_bytes + length_bytes + content_bytes

# 消息反序列化函数
def deserialize_message(data):
    """
    反序列化消息
    返回: (消息类型, 内容)
    """
    if len(data) < 8:
        return None, None
    # 解析消息类型和内容长度
    msg_type = int.from_bytes(data[0:4], byteorder='big')
    content_length = int.from_bytes(data[4:8], byteorder='big')
    # 检查数据长度是否足够
    if len(data) < 8 + content_length:
        return None, None
    # 提取内容
    content = data[8:8+content_length].decode('utf-8')
    return msg_type, content

# 发送消息函数
def send_message(conn, msg_type, content):
    """
    发送消息到指定连接
    """
    try:
        message = serialize_message(msg_type, content)
        conn.send(message)
        return True
    except Exception as e:
        if message_enabled:
            messagebox.showerror("错误",f"发送消息失败: {str(e)}")
        print(f"发送消息失败: {str(e)}")
        return False

# 广播消息函数
def broadcast_message(msg_type, content):
    """
    广播消息到所有已连接的客户端
    """
    for conn, addr in connected_clients:
        send_message(conn, msg_type, content)

# 聊天窗口全局变量
chat_window = None
chat_text = None
chat_entry = None

# 打开聊天窗口
def open_chat_window():
    """打开聊天窗口"""
    global chat_window, chat_text, chat_entry
    
    if chat_window is not None and chat_window.winfo_exists():
        chat_window.lift()
        return
    
    # 创建聊天窗口
    chat_window = Toplevel(root)
    chat_window.title("聊天")
    chat_window.geometry("500x400")
    chat_window.resizable(False, False)
    
    # 聊天消息显示区域
    chat_frame = ttk.Frame(chat_window)
    chat_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)
    
    # 滚动条
    scrollbar = ttk.Scrollbar(chat_frame)
    scrollbar.pack(side=RIGHT, fill=Y)
    
    # 文本显示区域
    chat_text = Text(chat_frame, wrap=WORD, yscrollcommand=scrollbar.set, state=DISABLED)
    chat_text.pack(fill=BOTH, expand=True)
    scrollbar.config(command=chat_text.yview)
    
    # 消息输入区域
    input_frame = ttk.Frame(chat_window)
    input_frame.pack(fill=X, padx=10, pady=10)
    
    chat_entry = ttk.Entry(input_frame, width=50)
    chat_entry.pack(side=LEFT, fill=X, expand=True, padx=(0, 10))
    chat_entry.bind('<Return>', send_chat_message)
    
    send_btn = ttk.Button(input_frame, text="发送", command=send_chat_message)
    send_btn.pack(side=RIGHT)

# 发送聊天消息
def send_chat_message(event=None):
    """发送聊天消息"""
    global chat_entry, chat_text
    
    message = chat_entry.get().strip()
    if not message:
        return
    
    if not connected_clients:
        messagebox.showerror("错误", "请先连接到其他设备")
        return
    
    # 广播消息
    broadcast_message(MESSAGE_TYPE_TEXT, message)
    
    # 在本地显示消息
    display_message(f"我: {message}", "send")
    
    # 清空输入框
    chat_entry.delete(0, END)

# 显示消息
def display_message(message, msg_type):
    """在聊天窗口显示消息"""
    global chat_text
    
    if chat_text is None:
        return
    
    chat_text.config(state=NORMAL)
    if msg_type == "send":
        # 发送的消息靠右显示
        chat_text.tag_configure("send", justify=RIGHT, foreground="blue")
        chat_text.insert(END, message + "\n", "send")
    else:
        # 接收的消息靠左显示
        chat_text.tag_configure("recv", justify=LEFT, foreground="green")
        chat_text.insert(END, message + "\n", "recv")
    chat_text.config(state=DISABLED)
    chat_text.see(END)

# 处理文本消息
def handle_text_message(conn, content):
    """处理文本消息"""
    # 从连接获取地址
    for c, addr in connected_clients:
        if c == conn:
            sender = f"{addr[0]}:{addr[1]}"
            break
    else:
        sender = "未知"
    
    # 显示消息
    display_message(f"{sender}: {content}", "recv")
    print(f"收到来自 {sender} 的消息: {content}")

# 尝试导入pywin32库，用于高级剪贴板操作
try:
    import win32clipboard
    import win32con
    from PIL import Image
    import io
    has_pywin32 = True
except ImportError:
    has_pywin32 = False
    messagebox.showwarning("警告","pywin32或Pillow库未安装，仅支持文本类型的剪贴板内容")

# 剪贴板内容类型常量
CLIPBOARD_TYPE_TEXT = 1
CLIPBOARD_TYPE_IMAGE = 2
CLIPBOARD_TYPE_FILES = 3

# 计算内容的哈希值
def get_content_hash(content):
    """计算内容的哈希值，用于判断是否重复"""
    if isinstance(content, str):
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    elif isinstance(content, bytes):
        return hashlib.md5(content).hexdigest()
    else:
        return hashlib.md5(str(content).encode('utf-8')).hexdigest()

# 剪贴板监听函数
def clipboard_listener():
    """监听剪贴板变化"""
    global clipboard_sync_enabled, last_clipboard_content, clipboard_listener_running
    clipboard_listener_running = True
    last_clipboard_hash = ""  # 存储最后一次传输的内容哈希值
    last_clipboard_type = None  # 存储最后一次传输的内容类型
    
    while clipboard_listener_running:
        try:
            if clipboard_sync_enabled:
                # 检查剪贴板内容
                if has_pywin32:
                    # 使用pywin32检查剪贴板内容
                    clipboard_data = get_clipboard_data()
                    if clipboard_data:
                        # 计算当前内容的哈希值
                        current_hash = get_content_hash(str(clipboard_data))
                        current_type = clipboard_data["type"]
                        # 检查是否与上次传输的内容相同
                        if current_hash != last_clipboard_hash:
                            # 更新哈希值和类型
                            last_clipboard_hash = current_hash
                            last_clipboard_type = current_type
                            # 构建剪贴板消息
                            clipboard_message = {
                                "type": current_type,
                                "content": clipboard_data["content"]
                            }
                            # 序列化并广播
                            broadcast_message(MESSAGE_TYPE_CLIPBOARD, json.dumps(clipboard_message))
                            # 更新最后剪贴板内容
                            last_clipboard_content = str(clipboard_message)
                else:
                    # 仅支持文本
                    try:
                        current_content = root.clipboard_get()
                        if current_content:
                            # 计算当前内容的哈希值
                            current_hash = get_content_hash(current_content)
                            # 检查是否与上次传输的内容相同
                            if current_hash != last_clipboard_hash:
                                # 更新哈希值
                                last_clipboard_hash = current_hash
                                # 更新最后剪贴板内容
                                last_clipboard_content = current_content
                                # 广播剪贴板内容
                                broadcast_message(MESSAGE_TYPE_CLIPBOARD, current_content)
                    except:
                        pass  # 忽略剪贴板错误
            time.sleep(1)  # 增加检查间隔，减少刷新频率
        except Exception as e:
            if message_enabled:
                messagebox.showerror("错误",f"剪贴板监听错误: {str(e)}")
            print(f"剪贴板监听错误: {str(e)}")
            time.sleep(2)

# 获取剪贴板数据
def get_clipboard_data():
    """获取剪贴板数据，支持文本、图片和文件"""
    try:
        win32clipboard.OpenClipboard()
        
        # 检查是否有文件（CF_HDROP格式）
        if win32clipboard.IsClipboardFormatAvailable(win32con.CF_HDROP):
            try:
                files = win32clipboard.GetClipboardData(win32con.CF_HDROP)
                if files:
                    # 对于文件，我们将文件路径作为文本处理
                    file_paths = "\n".join(files)
                    return {
                        "type": CLIPBOARD_TYPE_TEXT,  # 作为文本处理
                        "content": f"[文件] {file_paths}"
                    }
            except Exception as e:
                if message_enabled:
                    messagebox.showerror("错误",f"处理文件剪贴板错误: {str(e)}")
                print(f"处理文件剪贴板错误: {str(e)}")
        
        # 检查是否有图片
        elif win32clipboard.IsClipboardFormatAvailable(win32con.CF_DIB):
            try:
                # 获取图片数据
                dib = win32clipboard.GetClipboardData(win32con.CF_DIB)
                # 转换为PIL Image
                img = Image.open(io.BytesIO(dib))
                # 保存为PNG格式
                buffer = io.BytesIO()
                img.save(buffer, format="PNG")
                img_data = buffer.getvalue()
                return {
                    "type": CLIPBOARD_TYPE_IMAGE,
                    "content": img_data.hex()  # 转换为十六进制字符串传输
                }
            except Exception as e:
                if message_enabled:
                    messagebox.showerror("错误",f"处理图片剪贴板错误: {str(e)}")
                print(f"处理图片剪贴板错误: {str(e)}")
        
        # 检查是否有文本
        elif win32clipboard.IsClipboardFormatAvailable(win32con.CF_TEXT) or win32clipboard.IsClipboardFormatAvailable(win32con.CF_UNICODETEXT):
            text = win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
            if text:
                return {
                    "type": CLIPBOARD_TYPE_TEXT,
                    "content": text
                }
    except Exception as e:
        if message_enabled:
            messagebox.showerror("错误",f"获取剪贴板数据错误: {str(e)}")
        print(f"获取剪贴板数据错误: {str(e)}")
    finally:
        try:
            win32clipboard.CloseClipboard()
        except:
            pass
    return None

# 获取剪贴板内容
def get_clipboard_content():
    """获取剪贴板内容"""
    try:
        return root.clipboard_get()
    except:
        return ""

# 设置剪贴板内容
def set_clipboard_content(content):
    """设置剪贴板内容"""
    try:
        root.clipboard_clear()
        root.clipboard_append(content)
        root.update()
        return True
    except Exception as e:
        if message_enabled:
            messagebox.showerror("错误",f"设置剪贴板失败: {str(e)}")
        print(f"设置剪贴板失败: {str(e)}")
        return False

# 设置剪贴板数据

def set_clipboard_data(data):
    """设置剪贴板数据，支持文本、图片和文件"""
    try:
        if has_pywin32:
            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            
            if data["type"] == CLIPBOARD_TYPE_TEXT:
                # 设置文本
                win32clipboard.SetClipboardData(win32con.CF_UNICODETEXT, data["content"])
            elif data["type"] == CLIPBOARD_TYPE_IMAGE:
                # 设置图片
                try:
                    # 将十六进制字符串转换回字节
                    img_bytes = bytes.fromhex(data["content"])
                    # 转换为PIL Image
                    img = Image.open(io.BytesIO(img_bytes))
                    # 保存为BMP格式以确保Windows兼容性
                    bmp_buffer = io.BytesIO()
                    img.save(bmp_buffer, format="BMP")
                    bmp_data = bmp_buffer.getvalue()
                    # 提取DIB数据（去除BMP文件头）
                    if len(bmp_data) > 14:
                        dib_data = bmp_data[14:]  # 跳过BMP文件头
                        # 设置DIB格式数据
                        win32clipboard.SetClipboardData(win32con.CF_DIB, dib_data)
                except Exception as e:
                    if message_enabled:
                        messagebox.showerror("错误",f"设置图片剪贴板错误: {str(e)}")
                    print(f"设置图片剪贴板错误: {str(e)}")
            
            win32clipboard.CloseClipboard()
            return True
        else:
            # 仅支持文本
            if data.get("type") == CLIPBOARD_TYPE_TEXT:
                return set_clipboard_content(data["content"])
            else:
                print("未安装pywin32，无法处理非文本类型的剪贴板内容")
                return False
    except Exception as e:
        if message_enabled:
            messagebox.showerror("错误",f"设置剪贴板数据错误: {str(e)}")
        print(f"设置剪贴板数据错误: {str(e)}")
        try:
            win32clipboard.CloseClipboard()
        except:
            pass
        return False

# 处理剪贴板消息
def handle_clipboard_message(conn, content):
    """处理剪贴板消息"""
    if clipboard_sync_enabled:
        try:
            # 尝试解析为JSON格式
            clipboard_message = json.loads(content)
            # 设置剪贴板数据
            success = set_clipboard_data(clipboard_message)
            if success:
                print(f"剪贴板已更新，类型: {clipboard_message['type']}")
            else:
                print("设置剪贴板失败")
        except json.JSONDecodeError:
            # 兼容旧格式（纯文本）
            success = set_clipboard_content(content)
            if success:
                print(f"剪贴板已更新: {content}")
            else:
                print("设置剪贴板失败")
        except Exception as e:
            print(f"处理剪贴板消息错误: {str(e)}")

# 切换剪贴板同步
def toggle_clipboard_sync():
    """切换剪贴板同步状态"""
    global clipboard_sync_enabled
    clipboard_sync_enabled = not clipboard_sync_enabled
    sync_status = "开启" if clipboard_sync_enabled else "关闭"
    messagebox.showinfo("剪贴板同步", f"剪贴板同步已{sync_status}")

# 切换错误弹窗
def toggle_message_var(var):
    """切换错误弹窗状态"""
    global message_enabled
    message_enabled = var.get()
    if message_enabled:
        messagebox.showinfo("提示", "已启用错误弹窗")
    else:
        messagebox.showinfo("提示", "已禁用错误弹窗")

# 心跳机制
def heartbeat():
    """定期发送心跳包"""
    while True:
        try:
            if connected_clients:
                broadcast_message(MESSAGE_TYPE_HEARTBEAT, "ping")
            time.sleep(10)  # 每10秒发送一次心跳包
        except Exception as e:
            if message_enabled:
                messagebox.showerror("错误",f"心跳发送错误: {str(e)}")
            print(f"心跳发送错误: {str(e)}")
            time.sleep(5)

# 文件选择函数
def select_file():
    """选择文件并发送"""
    if not connected_clients:
        messagebox.showerror("错误", "请先连接到其他设备")
        return
    
    # 选择文件
    file_paths = filedialog.askopenfilenames(title="选择要发送的文件")
    if not file_paths:
        return
    
    # 发送每个文件
    for file_path in file_paths:
        send_file(file_path)

# 文件传输状态
file_transfer_status = {}

# 发送文件函数
def send_file(file_path):
    """发送文件到所有已连接的客户端"""
    global file_transfer_in_progress
    
    try:
        # 获取文件信息
        file_name = os.path.basename(file_path)
        file_size = os.path.getsize(file_path)
        
        # 构建文件信息
        file_info = {
            "name": file_name,
            "size": file_size,
            "path": file_path
        }
        
        # 广播文件信息
        broadcast_message(MESSAGE_TYPE_FILE_INFO, json.dumps(file_info))
        
        # 发送文件数据
        chunk_size = 4096  # 4KB 块
        sent_bytes = 0
        file_transfer_in_progress = True
        
        # 为每个客户端创建传输状态
        for conn, addr in connected_clients:
            file_transfer_status[(conn, addr)] = {
                "file_name": file_name,
                "file_size": file_size,
                "sent_bytes": 0,
                "save_path": None
            }
        
        with open(file_path, 'rb') as f:
            while sent_bytes < file_size and file_transfer_in_progress:
                # 读取块数据
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                
                # 发送文件数据
                for conn, addr in connected_clients:
                    try:
                        # 使用正确的消息格式发送文件数据
                        message = serialize_message(MESSAGE_TYPE_FILE, chunk)
                        conn.send(message)
                    except Exception as e:
                        if message_enabled:
                            messagebox.showerror("错误",f"发送文件数据失败到 {addr}: {str(e)}")
                        print(f"发送文件数据失败到 {addr}: {str(e)}")
                
                # 更新已发送字节数
                sent_bytes += len(chunk)
                
                # 计算进度并发送进度消息
                progress = int((sent_bytes / file_size) * 100)
                if progress % 5 == 0:  # 每5%发送一次进度
                    broadcast_message(MESSAGE_TYPE_PROGRESS, f"{file_name}:{progress}")
        
        # 发送完成消息
        broadcast_message(MESSAGE_TYPE_PROGRESS, f"{file_name}:100")
        messagebox.showinfo("成功", f"文件 {file_name} 发送完成")
        
    except Exception as e:
        if message_enabled:
            messagebox.showerror("错误", f"发送文件失败: {str(e)}")
        print(f"发送文件失败: {str(e)}")
    finally:
        file_transfer_in_progress = False

# 接收文件函数
def receive_file(file_info, data):
    """接收文件数据"""
    global file_transfer_in_progress
    
    try:
        # 解析文件信息
        file_name = file_info["name"]
        file_size = file_info["size"]
        save_path = os.path.join(default_save_dir, file_name)
        
        # 检查文件是否已存在
        if os.path.exists(save_path):
            # 生成唯一文件名
            base_name, ext = os.path.splitext(file_name)
            counter = 1
            while os.path.exists(os.path.join(default_save_dir, f"{base_name}_{counter}{ext}")):
                counter += 1
            save_path = os.path.join(default_save_dir, f"{base_name}_{counter}{ext}")
        
        # 写入文件
        with open(save_path, 'wb') as f:
            f.write(data)
        
        messagebox.showinfo("成功", f"文件 {file_name} 已接收并保存到 {save_path}")
        
    except Exception as e:
        if message_enabled:
            messagebox.showerror("错误", f"接收文件失败: {str(e)}")
        print(f"接收文件失败: {str(e)}")

# 处理文件信息消息
def handle_file_info_message(conn, content):
    """处理文件信息消息"""
    try:
        file_info = json.loads(content)
        file_name = file_info["name"]
        file_size = file_info["size"]
        
        # 询问用户是否接收文件
        response = messagebox.askyesno("文件接收", f"是否接收文件 '{file_name}' ({file_size} 字节)?")
        if not response:
            return
        
        # 准备接收文件数据
        file_transfer_queue.append((conn, file_info))
        
    except Exception as e:
        if message_enabled:
            messagebox.showerror("错误",f"处理文件信息错误: {str(e)}")
        print(f"处理文件信息错误: {str(e)}")

# 处理进度消息
def handle_progress_message(conn, content):
    """处理进度消息"""
    print(f"收到进度信息: {content}")
    # 这里将在后续实现进度显示逻辑



def on_delete_window():
    sock.close()
    root.destroy()

port=search_prot()
sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
sock.bind((your_ip,port))
sock.listen(1)

# 页面管理变量
current_page = None
pages = {}
pages_geometry = {
    "main": "500x400",
    "settings": "500x500",
    "operation": "500x400"
}

# 页面管理函数
def add_page(name, frame):
    """添加页面"""
    pages[name] = frame
    frame.pack_forget()  # 初始隐藏
    
def show_page(name):
    """显示指定页面"""
    global current_page
    if current_page:
        pages[current_page].pack_forget()
    current_page = name
    pages[name].pack(fill=BOTH, expand=True)
    root.geometry(pages_geometry[name])

# 启动服务器监听线程
server_thread = threading.Thread(target=wait_connect, daemon=True)
server_thread.start()

# 创建主窗口
root=Tk()
root.title("Interconnect Everythings")
root.geometry("500x400")
root.resizable(False,False)
root.iconbitmap(os.path.join(os.path.dirname(__file__), "icon.ico"))

# 关闭窗口时的处理
root.protocol("WM_DELETE_WINDOW", on_delete_window)

# 1. 创建主页
main_page = ttk.Frame(root)

# 主页内容
status_frame = ttk.Frame(main_page)
status_frame.place(x=50, y=20, width=400, height=60, anchor=NW)

status_label = ttk.Label(status_frame, text=f"连接状态: {connection_status}")
status_label.pack(anchor=W)

# 已连接设备列表
connected_devices_label = ttk.Label(status_frame, text="已连接设备: 无")
connected_devices_label.pack(anchor=W, pady=(5, 0))

# 本地信息
ip_label=ttk.Label(main_page,text="你的地址: "+your_ip+":"+str(port))
ip_label.place(x=50,y=80,anchor=NW)
password_label=ttk.Label(main_page,text="你的密码: 获取中...")
password_label.place(x=50,y=100,anchor=NW)
update_password_btn=ttk.Button(main_page,text="刷新密码",command=update_password,padding=(10,5))
update_password_btn.place(x=450,y=80,anchor=NE)

# 连接部分
connect_ip_frame=ttk.Frame(main_page)
connect_ip_frame.place(x=50,y=150,width=400,height=30,anchor=NW)
connect_ip_label=ttk.Label(connect_ip_frame,text="连接地址: ")
connect_ip_label.pack(side=LEFT, padx=5, pady=5)
connect_ip_entry=ttk.Entry(connect_ip_frame,width=47)
connect_ip_entry.pack(side=LEFT, fill=X, expand=True, padx=5, pady=5)

connect_password_frame=ttk.Frame(main_page)
connect_password_frame.place(x=50,y=180,width=400,height=30,anchor=NW)
connect_password_label=ttk.Label(connect_password_frame,text="连接密码: ")
connect_password_label.pack(side=LEFT, padx=5, pady=5)
connect_password_entry=ttk.Entry(connect_password_frame,width=47)
connect_password_entry.pack(side=LEFT, fill=X, expand=True, padx=5, pady=5)

# 设置按钮
settings_btn=ttk.Button(main_page,text="设置",padding=(10,5),command=lambda: show_page("settings"))
settings_btn.place(relx=0.35, y=220, anchor=N)

# 连接按钮
connect_btn=ttk.Button(main_page,text="连接",padding=(10,5),command=connect)
connect_btn.place(relx=0.65, y=220, anchor=N)

# 2. 创建设置页
settings_page = ttk.Frame(root)

# 设置页内容
settings_title = ttk.Label(settings_page, text="设置", font=('微软雅黑', 16))
settings_title.place(x=250, y=50, anchor=N)

# 功能设置
clipboard_frame = ttk.LabelFrame(settings_page, text="剪贴板同步")
clipboard_frame.place(x=50, y=100, width=400, height=80, anchor=NW)

clipboard_sync_var = BooleanVar(value=clipboard_sync_enabled)
clipboard_check = ttk.Checkbutton(clipboard_frame, text="启用剪贴板同步", variable=clipboard_sync_var, command=lambda: toggle_clipboard_sync_var(clipboard_sync_var))
clipboard_check.place(x=20, y=20, anchor=W)

# 文件保存路径设置
file_frame = ttk.LabelFrame(settings_page, text="文件设置")
file_frame.place(x=50, y=200, width=400, height=100, anchor=NW)

file_path_label = ttk.Label(file_frame, text=f"默认保存路径: {default_save_dir}")
file_path_label.place(x=20, y=20, anchor=W)

change_path_btn = ttk.Button(file_frame, text="更改路径", command=lambda: change_save_path(file_path_label))
change_path_btn.place(x=20, y=50, anchor=W)

# 其它设置
other_frame = ttk.LabelFrame(settings_page, text="其它")
other_frame.place(x=50, y=300, width=400, height=120, anchor=NW)

message_var = BooleanVar(value=message_enabled)
message_check = ttk.Checkbutton(other_frame, text="启用错误弹窗", variable=message_var, command=lambda: toggle_message_var(message_var))
message_check.place(x=20, y=20, anchor=W)

message_label = ttk.Label(other_frame, text="启用错误弹窗后，程序运行过程中发生错误时会弹窗提示。")
message_label.place(x=20, y=50, anchor=W)

# 返回按钮
back_btn = Button(settings_page, text="返回主页", borderwidth=0, command=lambda: show_page("main"))
back_btn.place(x=450, y=450, anchor=NE)

# 3. 创建连接操作页
operation_page = ttk.Frame(root)

# 操作页内容
operation_title = ttk.Label(operation_page, text="操作面板", font=('微软雅黑', 16))
operation_title.place(x=250, y=50, anchor=N)

# 功能按钮
file_btn=ttk.Button(operation_page,text="发送文件",padding=(15,10),command=select_file, width=20)
file_btn.place(x=250, y=150, anchor=N)

chat_btn=ttk.Button(operation_page,text="聊天",padding=(15,10),command=open_chat_window, width=20)
chat_btn.place(x=250, y=200, anchor=N)

# 断开连接按钮
disconnect_btn=ttk.Button(operation_page,text="断开连接",padding=(15,10),command=disconnect, width=20)
disconnect_btn.place(x=250, y=250, anchor=N)

# 返回按钮
back_to_main_btn = Button(operation_page, text="返回主页", borderwidth=0, command=lambda: show_page("main"))
back_to_main_btn.place(x=450, y=350, anchor=NE)

# 添加页面
add_page("main", main_page)
add_page("settings", settings_page)
add_page("operation", operation_page)

# 更新连接状态标签
def update_status_label():
    """更新连接状态标签"""
    global connection_status, connected_devices_label
    if 'status_label' in globals():
        status_label.config(text=f"连接状态: {connection_status}")
    
    # 更新已连接设备列表
    if connected_clients:
        device_list = "已连接设备: "
        for conn, addr in connected_clients:
            device_list += f"{addr[0]}:{addr[1]}, "
        device_list = device_list.rstrip(", ")
    else:
        device_list = "已连接设备: 无"
    
    if 'connected_devices_label' in globals():
        connected_devices_label.config(text=device_list)
    
    # 更新连接按钮
    if 'connect_btn' in globals():
        if connected_clients:
            connect_btn.config(text="操作面板", command=lambda: show_page("operation"))
        else:
            connect_btn.config(text="连接", command=connect)

# 切换剪贴板同步（使用变量）
def toggle_clipboard_sync_var(var):
    """切换剪贴板同步状态（使用变量）"""
    global clipboard_sync_enabled
    clipboard_sync_enabled = var.get()
    sync_status = "开启" if clipboard_sync_enabled else "关闭"
    messagebox.showinfo("剪贴板同步", f"剪贴板同步已{sync_status}")

# 更改保存路径
def change_save_path(label):
    """更改文件保存路径"""
    global default_save_dir
    new_path = filedialog.askdirectory(title="选择保存路径")
    if new_path:
        default_save_dir = new_path
        label.config(text=f"默认保存路径: {default_save_dir}")
        messagebox.showinfo("保存路径", f"保存路径已更改为: {default_save_dir}")

# 启动剪贴板监听线程
clipboard_thread = threading.Thread(target=clipboard_listener, daemon=True)
clipboard_thread.start()

# 启动心跳线程
heartbeat_thread = threading.Thread(target=heartbeat, daemon=True)
heartbeat_thread.start()



# 修改handle_client函数，接收连接后切换到操作页
def handle_client(conn, addr):
    """处理已建立的连接"""
    global connection_status
    try:
        # 添加到已连接客户端列表
        connected_clients.append((conn, addr))
        connection_status = f"已连接到 {addr[0]}:{addr[1]}"
        update_status_label()
        # 切换到操作页
        show_page("operation")
        
        # 持续接收消息
        while True:
            # 先接收消息头（8字节）
            header = conn.recv(8)
            if not header:
                break
            
            # 解析消息类型和长度
            msg_type = int.from_bytes(header[0:4], byteorder='big')
            content_length = int.from_bytes(header[4:8], byteorder='big')
            
            # 接收消息内容
            content = b''
            remaining = content_length
            while remaining > 0:
                chunk = conn.recv(min(4096, remaining))
                if not chunk:
                    break
                content += chunk
                remaining -= len(chunk)
            
            if remaining > 0:
                break
            
            # 根据消息类型处理
            if msg_type == MESSAGE_TYPE_TEXT:
                handle_text_message(conn, content.decode('utf-8'))
            elif msg_type == MESSAGE_TYPE_FILE_INFO:
                handle_file_info_message(conn, content.decode('utf-8'))
            elif msg_type == MESSAGE_TYPE_FILE:
                # 处理二进制文件数据
                handle_binary_file(conn, content)
            elif msg_type == MESSAGE_TYPE_CLIPBOARD:
                handle_clipboard_message(conn, content.decode('utf-8'))
            elif msg_type == MESSAGE_TYPE_PROGRESS:
                handle_progress_message(conn, content.decode('utf-8'))
            elif msg_type == MESSAGE_TYPE_HEARTBEAT:
                # 心跳包，无需特殊处理
                print("收到心跳包")
            else:
                print(f"未知消息类型: {msg_type}")
    except Exception as e:
        if message_enabled:
            messagebox.showerror("错误",f"连接处理错误: {str(e)}")
        print(f"连接处理错误: {str(e)}")
    finally:
        # 从列表中移除
        if (conn, addr) in connected_clients:
            connected_clients.remove((conn, addr))
        connection_status = "未连接"
        update_status_label()
        # 切换回主页
        show_page("main")
        conn.close()

# 初始更新密码
update_password()

# 显示主页
show_page("main")

root.mainloop()
