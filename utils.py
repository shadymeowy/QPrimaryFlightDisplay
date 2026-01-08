from typing import Any, List, Tuple, Optional, Callable, Dict, Union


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
            raise KeyError(f"Key '{key}' not found (strict mode: no new keys allowed)")

        if len(candidates) > 1:
            raise KeyError(f"Ambiguous key: '{key}' matches {candidates}")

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
