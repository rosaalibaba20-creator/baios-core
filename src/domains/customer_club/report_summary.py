def summarize_counts(new_members, returning_members):
    if type(new_members) is not int or type(returning_members) is not int:
        raise ValueError('Invalid counts')
    if new_members < 0 or returning_members < 0:
        raise ValueError('Invalid counts')
    return {'new_members': new_members, 'returning_members': returning_members}
