import asyncio
import websockets
import os
import json
import uuid
import sys
import re
import aiohttp
import base64
import random
import string

DEFAULT_CONFIG = {
    "websocket": {
        "url": "ws://127.0.0.1:3001",
        "ping_interval": 30,
        "reconnect_delay": 5,
        "token": ""
    },
    "http": {
        "base_url": "http://127.0.0.1:3000",
        "timeout": 10,
        "token": ""
    },
    "keyword_file": "txt.txt",
    "image_folder": "img",
    "auto_create_files": True
}

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

def init_config_file(file_path):
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(DEFAULT_CONFIG, f, indent=2, ensure_ascii=False)
        print(f"[初始化] 已创建默认配置文件: {file_path}")
        return True
    except Exception as e:
        print(f"[错误] 创建配置文件失败: {str(e)}")
        return False

def load_config(config_path):
    if not os.path.exists(config_path):
        print(f"[提示] 配置文件 {config_path} 不存在")
        if DEFAULT_CONFIG["auto_create_files"]:
            if not init_config_file(config_path):
                return None
        else:
            return None
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
            merged_config = {**DEFAULT_CONFIG, **config}
            merged_config["websocket"] = {**DEFAULT_CONFIG["websocket"], **config.get("websocket", {})}
            merged_config["http"] = {**DEFAULT_CONFIG["http"], **config.get("http", {})}
            print("[配置] 加载成功")
            print(f"| WebSocket地址: {merged_config['websocket']['url']}")
            print(f"| HTTP地址: {merged_config['http']['base_url']}")
            print(f"| 词库文件: {merged_config['keyword_file']}")
            print(f"| 图片文件夹: {merged_config['image_folder']}")
            
            ws_token = merged_config["websocket"]["token"]
            http_token = merged_config["http"]["token"]
            print(f"| WebSocket Token: {'已设置' if ws_token else '未设置'}")
            print(f"| HTTP Token: {'已设置' if http_token else '未设置'}")
            
            return merged_config
    except json.JSONDecodeError:
        print("[错误] 配置文件格式错误，请检查JSON语法")
    except Exception as e:
        print(f"[错误] 加载配置失败: {str(e)}")
    return None

async def send_http_request(session, config, group_id, message):
    try:
        url = f"{config['http']['base_url']}/send_group_msg"
        payload = {
            "group_id": group_id,
            "message": message
        }
        
        headers = {}
        token = config['http']['token']
        if token:
            headers['Authorization'] = f'Bearer {token}'
        
        async with session.post(
            url, 
            json=payload, 
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=config['http']['timeout'])
        ) as response:
            if response.status == 200:
                result = await response.json()
                if result.get('status') == 'ok':
                    return True
                else:
                    print(f"[HTTP错误] 发送失败: {result}")
                    return False
            elif response.status == 401:
                print("[HTTP错误] Token认证失败")
                return False
            else:
                print(f"[HTTP错误] 状态码: {response.status}")
                return False
    except asyncio.TimeoutError:
        print("[HTTP错误] 请求超时")
        return False
    except Exception as e:
        print(f"[HTTP错误] 发送失败: {str(e)}")
        return False

async def send_image_message(session, config, group_id, image_name):
    image_name = re.sub(r'[<>:"/\\|?*]', '', image_name)
    image_name = image_name.strip().lstrip(':').rstrip(':')
    
    image_path = os.path.join(config['image_folder'], image_name)
    
    if not os.path.exists(image_path):
        print(f"[图片错误] 图片文件不存在: {image_path}")
        try:
            img_files = os.listdir(config['image_folder'])
            print(f"[调试] 图片文件夹内容: {img_files}")
        except Exception as e:
            print(f"[调试] 无法列出图片文件夹内容: {str(e)}")
        return None
    
    try:
        valid_extensions = ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp')
        if not image_name.lower().endswith(valid_extensions):
            print(f"[图片错误] 不支持的图片格式: {image_name}")
            return None
            
        with open(image_path, 'rb') as f:
            image_data = f.read()
        image_base64 = base64.b64encode(image_data).decode('utf-8')
        
        cq_image = f"[CQ:image,file=base64://{image_base64}]"
        
        return cq_image
        
    except Exception as e:
        print(f"[图片错误] 处理图片失败: {str(e)}")
        return None

def process_random_content(content):
    number_pattern = r'\[随机:数字:范围\((\d+)~(\d+)\)\]'
    matches = re.findall(number_pattern, content)
    for min_val, max_val in matches:
        try:
            min_val = int(min_val)
            max_val = int(max_val)
            if min_val > max_val:
                min_val, max_val = max_val, min_val
            random_num = random.randint(min_val, max_val)
            content = content.replace(f'[随机:数字:范围({min_val}~{max_val})]', str(random_num))
            print(f"[随机] 数字: {min_val}~{max_val} -> {random_num}")
        except ValueError:
            print(f"[随机错误] 无效的数字范围: {min_val}~{max_val}")
    
    if '[随机:数字]' in content:
        random_num = random.randint(1, 10)
        content = content.replace('[随机:数字]', str(random_num))
        print(f"[随机] 数字(默认1-10) -> {random_num}")
    
    if '[随机:字母]' in content:
        random_letter = random.choice(string.ascii_letters)
        content = content.replace('[随机:字母]', random_letter)
        print(f"[随机] 字母 -> {random_letter}")
    
    if '[随机:小写字母]' in content:
        random_lower = random.choice(string.ascii_lowercase)
        content = content.replace('[随机:小写字母]', random_lower)
        print(f"[随机] 小写字母 -> {random_lower}")
    
    if '[随机:大写字母]' in content:
        random_upper = random.choice(string.ascii_uppercase)
        content = content.replace('[随机:大写字母]', random_upper)
        print(f"[随机] 大写字母 -> {random_upper}")
    
    custom_pattern = r'\[随机:([^]]+)\]'
    matches = re.findall(custom_pattern, content)
    for match in matches:
        if match.startswith('数字:范围') or match in ['数字', '字母', '小写字母', '大写字母']:
            continue
            
        options = [opt.strip() for opt in match.split(',')]
        if options:
            random_choice = random.choice(options)
            content = content.replace(f'[随机:{match}]', random_choice)
            print(f"[随机] 自定义列表: {options} -> {random_choice}")
    
    return content

async def process_message_content(session, config, content):
    max_iterations = 5
    for i in range(max_iterations):
        old_content = content
        
        content = process_random_content(content)
        
        pattern = r'\[图片:(.*?)\]'
        matches = re.findall(pattern, content)
        
        if not matches:
            break
            
        for image_name in matches:
            clean_image_name = re.sub(r'[<>:"/\\|?*]', '', image_name)
            clean_image_name = clean_image_name.strip().lstrip(':').rstrip(':')
            
            cq_code = await send_image_message(session, config, None, clean_image_name)
            
            if cq_code:
                content = content.replace(f'[图片:{image_name}]', cq_code)
                print(f"[处理] 替换图片标记: {image_name} -> {cq_code[:50]}...")
            else:
                content = content.replace(f'[图片:{image_name}]', f'[图片加载失败: {image_name}]')
                print(f"[处理] 图片处理失败: {image_name}")
        
        if content == old_content:
            break
    
    return content

def load_keywords(file_path, auto_create=True):
    keywords = []
    if not os.path.exists(file_path) and auto_create:
        print(f"[提示] 词库文件 {file_path} 不存在")
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write("测试/测试回复\n菜单/默认菜单\n*测试*/全通配符测试\n看狗狗/[图片:1.png]\n随机/你随机了数字：[随机:数字] 随机了字母 [随机:字母] 还有自定义 [随机:小,大,中,1,a,13]\n嵌套测试/测试[图片:[随机:1,2,3].png]")
                
            print(f"[初始化] 已创建默认词库文件: {file_path}")
        except Exception as e:
            print(f"[错误] 创建词库文件失败: {str(e)}")
            return []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line or '/' not in line:
                    continue
                
                key, _, value = line.partition('/')
                key = key.strip()
                processed_value = value.replace('\\r', '\r').replace('\\n', '\n').strip()
                
                print(f"[调试] 第{line_num}行: 关键词={key!r}, 回复={processed_value!r}")
                
                escaped = re.escape(key)
                escaped = escaped.replace(r'\*', '*') 
                pattern_str = escaped.replace('*', '.*')
                pattern_str = f'^{pattern_str}$'  
                
                try:
                    regex = re.compile(pattern_str)
                except re.error as e:
                    print(f"[错误] 第{line_num}行无效模式: {pattern_str} ({e})")
                    continue
                
                keywords.append((regex, processed_value))
                print(f"[加载] 词条: {key!r} => {processed_value!r} (模式: {pattern_str})")
        
        print(f"[成功] 加载 {len(keywords)} 个词条")
        return keywords
    except Exception as e:
        print(f"[错误] 加载词库失败: {str(e)}")
        return []

async def handle_connection(websocket, keywords, config, session):
    try:
        async for message in websocket:
            try:
                msg = json.loads(message)
                if msg.get('self_id') == msg.get('user_id'):
                    continue
                
                clean_msg = msg.get('raw_message', '').strip()
                print(f"[收到] 消息: {clean_msg!r}")
                
                if msg.get('message_type') != 'group':
                    continue
                
                response = None
                for pattern, resp in keywords:
                    if pattern.fullmatch(clean_msg):
                        response = resp
                        break
                
                if not response:
                    continue
                
                processed_content = await process_message_content(session, config, response)
                
                success = await send_http_request(session, config, msg['group_id'], processed_content)
                if success:
                    print(f"[发送] 回复: {processed_content!r}")
                else:
                    print(f"[发送] 失败: {processed_content!r}")
                
            except json.JSONDecodeError:
                print("[协议错误] 无效JSON数据")
            except KeyError as e:
                print(f"[协议错误] 缺少字段: {str(e)}")
    except websockets.ConnectionClosed as e:
        print(f"[断开] 连接关闭: {e.code}/{e.reason}")

async def main():
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    config = load_config(config_path)
    if not config:
        print("[致命错误] 无法加载配置")
        return
    
    if not os.path.exists(config["image_folder"]):
        os.makedirs(config["image_folder"])
        print(f"[初始化] 已创建图片文件夹: {config['image_folder']}")
    else:
        try:
            img_files = os.listdir(config["image_folder"])
            print(f"[初始化] 图片文件夹内容: {img_files}")
        except Exception as e:
            print(f"[初始化] 无法列出图片文件夹内容: {str(e)}")
    
    async with aiohttp.ClientSession() as session:
        while True:
            try:
                keywords = load_keywords(config["keyword_file"])
                if not keywords:
                    print("[等待] 10秒后重试词库加载...")
                    await asyncio.sleep(10)
                    continue
                
                ws_config = config["websocket"]
                
                url = ws_config["url"]
                token = ws_config.get('token')
                if token:
                    separator = '&' if '?' in url else '?'
                    url = f"{url}{separator}access_token={token}"
                
                async with websockets.connect(
                    url,
                    ping_interval=ws_config["ping_interval"]
                ) as websocket:
                    print(f"[连接] 成功连接到 {ws_config['url']}")
                    await handle_connection(websocket, keywords, config, session)
                    
            except websockets.InvalidURI:
                print(f"[配置错误] 无效的WebSocket地址: {ws_config['url']}")
                break
            except websockets.InvalidHandshake:
                print("[认证错误] WebSocket握手失败，可能是Token错误")
            except ConnectionRefusedError:
                print("[连接拒绝] 服务器未响应")
            except Exception as e:
                print(f"[连接错误] {str(e)}")
            
            print(f"[重连] {ws_config['reconnect_delay']}秒后重试...")
            await asyncio.sleep(ws_config["reconnect_delay"])

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[退出] 用户终止操作")
