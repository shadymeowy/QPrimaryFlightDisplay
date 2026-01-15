from typing import Any, List, Tuple, Optional, Callable, Dict, Union
import copy
import re


class PrefixDict(dict):
    """相较于普通字典，这个字典支持双向前缀匹配，对于全键匹配与默认dict相同，若仅提供前缀则按前缀匹配，若提供全称但设定的键是前缀也可匹配。出现冲突则在查询时报错
    1. 仅初始化时可指定键值对。不能动态创建(这是为了防止一些情况出现未按指定执行的意外, 报错比执行下去好.)
    2. 后续赋值(set)和读取(get)均遵循双向前缀匹配规则。
    3. 禁止创建新键：如果赋值时的键无法匹配到现有的任何键，直接报错。
    """

    def _get_real_key(self, key):
        """核心匹配逻辑"""
        # 1. 尝试精确匹配 (O(1))
        if key in self:
            return key

        # 2. 类型检查（只处理字符串进行模糊匹配）
        if not isinstance(key, str):
            raise KeyError(f"Key '{key}' not found and is not a string")

        # 3. 寻找模糊匹配的候选键
        candidates = []
        for k in self:
            if not isinstance(k, str):
                continue

            # 双向匹配逻辑: 查询键是字典键的前缀 OR 字典键是查询键的前缀
            if key.startswith(k) or k.startswith(key):
                candidates.append(k)

        # 4. 结果判定
        if not candidates:
            raise KeyError(f"Key '{key}' not found (strict mode: new keys are not allowed)")

        if len(candidates) > 1:
            raise KeyError(f"ambiguous key: '{key}' matches {candidates} with multiple matches, cannot determine which one to choose.")

        return candidates[0]

    def __getitem__(self, key):
        real_key = self._get_real_key(key)
        return super().__getitem__(real_key)

    def __setitem__(self, key, value):
        # 强制查找，找不到则报错，禁止新建
        real_key = self._get_real_key(key)
        super().__setitem__(real_key, value)

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default

    def __deepcopy__(self, memo):
        # 绕过 __init__ 创建一个新的空实例
        cls = self.__class__
        new_obj = cls.__new__(cls)
        memo[id(self)] = new_obj
        for k, v in self.items():
            dict.__setitem__(new_obj, copy.deepcopy(k, memo), copy.deepcopy(v, memo))
        if hasattr(self, '__dict__'):
            new_obj.__dict__.update(copy.deepcopy(self.__dict__, memo))
        return new_obj


class TypedPrefixDict(PrefixDict):
    '''带有格式的字典, 保证一次初始化后格式不带变的, 赋值时会自动尝试转格式, 失败了直接报错'''

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._type_map = {k: type(v) for k, v in self.items()}

    def __setitem__(self, key, value):
        real_key = self._get_real_key(key)
        target_type = self._type_map[real_key]
        if not isinstance(value, target_type) and target_type is not type(None):
            try:
                value = target_type(value)
            except (ValueError, TypeError) as e:
                raise TypeError(f"Cannot convert value of '{key}' to {target_type.__name__}") from e
        super().__setitem__(real_key, value)


def clever_format(nums: List[int | float] | int | float, format="{:7.3f}") -> List[str]:
    '''清晰的数值格式化显示'''
    clever_nums = []

    if not isinstance(nums, list):
        nums = [nums]

    for num in nums:
        if num > 1e12:
            clever_nums.append(format.format(num / 1e12) + "T")
        elif num > 1e9:
            clever_nums.append(format.format(num / 1e9) + "G")
        elif num > 1e6:
            clever_nums.append(format.format(num / 1e6) + "M")
        elif num > 1e3:
            clever_nums.append(format.format(num / 1e3) + "K")
        else:
            clever_nums.append(format.format(num) + "B")

    clever_nums = clever_nums[0] if len(clever_nums) == 1 else (*clever_nums, )

    return clever_nums


class print_color():

    def __init__(self) -> None:
        # utils.py
        self.color_set = PrefixDict({
            'pink': '\033[95m',       # ANSI 粉色
            'blue': '\033[94m',       # ANSI 蓝色
            'light_blue': '\033[96m', # ANSI 浅蓝色
            'green': '\033[92m',      # ANSI 绿色
            'yellow': '\033[93m',     # ANSI 黄色
            'red': '\033[91m',        # ANSI 红色
            'Bold': '\033[1m',        # ANSI 加粗
            'Line': '\033[4m',        # ANSI 下划线
            'ENDC': '\033[0m'         # 恢复默认颜色
        })
        self.log_level = 0            # 0 info  , 1 note, 2 warn , 3 error

    def call(self, *args: Any, **kwds: Any) -> Any:
        if 'color' not in kwds:
            kwds['color'] = '\033[0m'
        if 'head' not in kwds:
            kwds['head'] = ''
        print(self.color_set[kwds["color"]] + kwds["head"], end='')
        kwds.pop('color')
        kwds.pop('head')
        print(end='', *args, **kwds)
        print(self.color_set['ENDC'])

    def info(self, *args: Any, **kwds: Any):
        if self.log_level > 0: return
        print("[info]  ", end="")
        print(*args, **kwds)

    def note(self, *args: Any, **kwds: Any):
        if self.log_level > 1: return
        self.call(color="light_blue", head='[note]  ', *args, **kwds)

    def warn(self, *args: Any, **kwds: Any):
        if self.log_level > 2: return
        self.call(color="yellow", head='[warn]  ', *args, **kwds)

    def err(self, *args: Any, **kwds: Any):
        self.call(color="red", head='[error] ', *args, **kwds)

    def errstr(self, input): # assert 用这个，获得字符串，而非直接输出内容
        return self.color_set['red'] + input + self.color_set['ENDC']

    def set_log_level(self, level):
        '''
        设置日志级别:
            0 info
            1 note
            2 warn
            3 error
        '''
        self.log_level = level


log = print_color() # 实例化一个用来输出日志的对象


def command_str(func_prefixdict: dict, cmd: str):
    """
    解析并执行命令字符串。基于prefixdict的双向指令解析, 即指令可以不完整, 会自动匹配最接近的那个

    参数:
        func_prefixdict (dict): 一个字典，键为命令前缀，值为对应的函数。
        cmd (str): 要解析和执行的命令字符串。

    功能:
        1. 检查命令字符串是否为空，若为空则返回。
        2. 将命令字符串拆分为命令名和参数列表。
        3. 根据命令名从 func_prefixdict 中查找对应的函数。
        4. 若找不到对应函数，则记录错误信息并返回。
        5. 执行找到的函数，并传递参数列表作为参数。若执行过程中发生错误，记录相应的错误信息。
    """
    if not cmd or not cmd.strip():
        return

    try:
        parts = cmd.split()
    except ValueError as e:
        log.err(f"Command parsing failed: {e}")
        return

    cmd_name = parts[0]
    cmd_args = parts[1:]

    func = func_prefixdict[cmd_name]
    if not func:
        log.err(f"Command not found: {cmd_name}")
        return

    try:
        func(*cmd_args)
    except TypeError as e:
        log.err(f"Command '{cmd_name}' parameter error: {e}")
    except Exception as e:
        log.err(f"Command '{cmd_name}' crashed during execution: {e}")


def clean_comments_and_whitespace(input_str: str) -> str:
    """
    移除字符串中的多行注释(/* */)、单行注释(最后一个//到换行)，并清理多余空白字符
    
    处理规则：
    1. 删除所有多行注释 /* ... */（包括跨行的）
    2. 删除每行最后一个//到换行符之间的所有内容（含//和换行）
    3. 清理每行首尾的空格、制表符
    4. 删除多余的空行（仅保留有效内容的换行）
    
    参数:
        input_str: 包含注释和多余空白的原始字符串
        
    返回:
        清理后的干净字符串
    """
    str_without_multi_comments = re.sub(r"/\*[\s\S]*?\*/", "", input_str)

    lines = str_without_multi_comments.splitlines() # 按行分割，不保留换行符
    processed_lines = []

    for line in lines:
        last_comment_pos = line.rfind("//")
        if last_comment_pos != -1:
            clean_line = line[:last_comment_pos]
        else:
            clean_line = line

        clean_line_stripped = clean_line.strip()
        if clean_line_stripped:
            processed_lines.append(clean_line_stripped)
    return "\n".join(processed_lines)


if __name__ == "__main__":

    # 测试指令执行函数
    def foo():
        log.note("foo")

    def bar1(a):
        log.note(f"foo1 {a}")

    def bar2(a, b):
        log.note(f"foo2 {a}, {b}")

    cmddict = PrefixDict(foo=foo, bar1=bar1, bar2=bar2)

    command_str(cmddict, "foo")
    command_str(cmddict, "bar1 10")
    command_str(cmddict, "bar2 20 30")

    x = TypedPrefixDict(a=1, b=2.3, c="test")
    print(x)
    x["c"] = 123
    x["b"] = "16"
    x["a"] = "2"
    print(x)

    # 测试输入
    test_input = """
{
  "name": "张三",  // 用户名  // 第二个单行注释  
  "age": 20       /* 多行
  注释跨行了 */   // 行尾注释
  "gender": "男"  \t  /* 单行多行注释 */  
}
// 整行注释
\t"hobby": "编程字符串内的不会被删"  // 注释在最后  
"""

    result = clean_comments_and_whitespace(test_input)
    print("处理前：")
    print(test_input)
    print("-" * 60)
    print("处理后：")
    print(result)
