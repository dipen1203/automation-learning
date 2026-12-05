import string
import secrets


def generate_password(length=8):
    chars = string.ascii_letters + string.digits
    return ''.join(secrets.choice(chars) for _ in range(length))


def user_cmd_gen(user, priv):
    password = generate_password()
    conf_list = [f"username {user} privilege {priv} secret {password}"]
    return conf_list


def users_cmd_gen(*args):
    cmd_list = []
    for user in args:
        password = generate_password()
        user_cmd = f"username {user['name']} privilege {user['priv']} secret {password}"
        cmd_list.append(user_cmd)
    return cmd_list


if __name__ == "__main__":
    # Example 1: Single user
    single_cmd = user_cmd_gen("admin1", 15)
    print("Single user command:")
    print(single_cmd)

    # Example 2: Multiple users
    user1 = {"name": "netadmin", "priv": 15}
    user2 = {"name": "helpdesk", "priv": 5}
    user3 = {"name": "auditor", "priv": 1}

    multi_cmds = users_cmd_gen(user1, user2, user3)
    print("\nMultiple user commands:")
    for cmd in multi_cmds:
        print(cmd)
