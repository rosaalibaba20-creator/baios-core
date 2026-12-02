def returning_rate_bps(current, previous):
    if type(current) is not int or type(previous) is not int:
        raise ValueError('Invalid counts')
    if current < 0 or previous < 0:
        raise ValueError('Invalid counts')
    if previous == 0:
        return None
    return (current - previous) * 10000 // previous
