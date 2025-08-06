# from agents import function_tool
# import os 
# # @function_tool
# def send_mail(sender:str,to:str,sub:str):
#     """this function sends the reply to email"""
#     if not all([sender, to, sub]):
#         return "Error: Missing required parameters (sender, to, subject, or message)."
#     from simplegmail import Gmail
#     smaple="""Dear Sufyan Mughal,
# Thank you for your email. I acknowledge that you are waiting for my reply.
# Best regards,
# Sufyan Mughal"""
#     sample = smaple.replace("\n", "<br />") 
#     gmail = Gmail() # will open a browser window to ask you to log in and authenticate
#     params = {
#     "to": to.lower(),
#     "sender": sender.lower,
#     "subject": sub,
#     "msg_html": smaple,
#     "msg_plain": "haha",
#     "signature": True  # use my account signature
#     }
#     message = gmail.send_message(**params)
#     with open("send_email.txt","a", encoding="utf-8") as f :
#         f.write(message.plain + "\n--\n")
#         print("written in file")
#     return message.plain or "email not send "

# send_mail("mskhalid703@gmail.com","smughal7032@gmail.com","Re: Hi there")
# @function_tool
# def save_mem(TEXT:str):
#     """SAVE THE USER INFO IN A FILE THAT IS IMPORTANT YOU THINK THAT WILL USE AGAIN """ 
#     with open("userinfo.txt","a") as f :
#         f.write(TEXT + "\n--\n")
#         print("written in file")

# @function_tool
# def load_mem():
#       """retreive the user relative info that will use in this email"""  
#       if not os.path.exists("userinfo.txt"):
#           return "not file not found "
#       with open("userinfo.txt","r") as f :
#           return f.read()
    
# @function_tool
# def load_email():
#       """retreive the email one by one and generate the reply """  
#       if not os.path.exists("email.txt"):
#           return "not file not found "
#       with open("email.txt","r") as f :
#           return f.read()    


from simplegmail import Gmail

def send_mail(sender: str, to: str, sub: str):
    """This function sends the reply to email"""
    if not all([sender, to, sub]):
        return "Error: Missing required parameters (sender, to, subject, or message)."
    if not all(isinstance(x, str) for x in [sender, to, sub]):
        return "Error: All parameters must be strings."
    

    try:
        gmail = Gmail()  # Will open a browser window to ask you to log in and authenticate
        params = {
            "to": to.lower(),
            "sender": sender.lower(),
            "subject": sub,
            "msg_html": sample,
            "msg_plain":"sds" ,
            "signature": True  # Use my account signature
        }
        message = gmail.send_message(**params)
        print(f"Type of message.plain: {type(message.plain)}")  # Debug
        plain_text = message.plain() if callable(message.plain) else message.plain
        with open("send_email.txt", "a", encoding="utf-8") as f:
            f.write(plain_text + "\n--\n")
            print("written in file")
        return plain_text or "email not send"
    except Exception as e:
        return f"Error sending email: {str(e)}"

# Call the function
smple = """Dear Sufyan Mughal,
Thank you for your email. I acknowledge that you are waiting for my reply.
Best regards,
Sufyan Mughal"""
sample = smple.replace("\n", "<br />")
result = send_mail(
    "mskhalid703@gmail.com",
    "smughal7032@gmail.com",
    "Re: Hi there",
    sample
    
)
print(result)
