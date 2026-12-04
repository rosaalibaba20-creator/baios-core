def returning_delta(current, previous):
    if type(current) is not int or type(previous) is not int:
        raise ValueError('Invalid counts')
    if current < 0 or previous < 0:
        raise ValueError('Invalid counts')
    return current - previous
