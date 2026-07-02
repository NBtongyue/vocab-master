"""SM-2 间隔重复算法"""


def calculate_srs(quality, current_ease_factor=2.5, current_interval=0, current_repetitions=0):
    """
    根据SM-2算法计算下次复习参数

    quality: 0=完全忘记, 1=模糊, 2=勉强, 3=记得, 4=容易, 5=非常容易
    """
    quality = max(0, min(5, quality))
    # 处理None值
    if current_ease_factor is None:
        current_ease_factor = 2.5
    if current_interval is None:
        current_interval = 0
    if current_repetitions is None:
        current_repetitions = 0

    if quality >= 3:
        if current_repetitions == 0:
            new_interval = 1
        elif current_repetitions == 1:
            new_interval = 6
        else:
            new_interval = round(current_interval * current_ease_factor)
        new_repetitions = current_repetitions + 1
    else:
        new_interval = 1
        new_repetitions = 0

    # 更新简易度因子
    new_ease_factor = current_ease_factor + (
        0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)
    )
    new_ease_factor = max(1.3, new_ease_factor)

    return {
        'ease_factor': round(new_ease_factor, 2),
        'interval': new_interval,
        'repetitions': new_repetitions,
    }


def get_state_from_srs(repetitions, interval):
    """根据SRS参数返回学习状态"""
    if repetitions == 0:
        return 'learning'
    elif repetitions >= 5 and interval >= 21:
        return 'mastered'
    elif repetitions >= 2:
        return 'review'
    else:
        return 'learning'