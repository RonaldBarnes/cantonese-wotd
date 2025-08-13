
"""
	Updates Subject: in Cantonese Word of the Day emails

		All Subject lines are the same and do not indicate The Word.
		This will put the word - kanji and jyutpin - into
		the Subject for searchability

	Run in folder (note: using Maildir but not Layout=FS (yet)):

	/home/vmail/bclug.ca/admin/email/.INBOX.Cantonese WotD/cur

	Params:

	files in /home/vmail/bclug.ca/admin/email/.INBOX/Cantonese_WotD.raw/curr

	Output:

	Output files written into folder ../new/ where Dovecot detects and processes
	them into ../cur
"""

from email.parser import BytesParser
## from email.parser import Parser
from email.policy import default

import sys

from os.path import basename, exists
from shutil import chown


## Nifty method to display as key=value:
## print( f"{sys.argv[0]=}" )

msg_file_input = None
msg_file_output = None

try:
	msg_file_input = sys.argv[1];
	## Remove path heirarchies and IMAP status flags:
	msg_file_output = f"{basename(msg_file_input).split(',')[0]}"
	print( f"output file: {msg_file_output}"  )

except IndexError:
	print(
		f"\nERROR:"
		f"\n------"
		f"\n{sys.argv[0].split('/')[-1]}\n",
		f"requires a file name for an email message to parse"
		)
	sys.exit()

## sys.exit()



## Read an email message from a Maildir file:
with open(msg_file_input, 'rb') as fp:
	message = BytesParser(policy=default).parse(fp)


#  Now the header items can be accessed as a dictionary:
## print( f"To: {message['to']}" )
## print( f"From: {message['from']}" )
## print( f"Subject: {message['subject']}" )
## print( f"Received-SPF: {message['Received-SPF']}" )


"""
## message["Content-Transfer-Encoding"] = "QUOTED-PRINTABLE"

for key,value in message.items():
	## print( message[0:5] )
	print( f"key: {key} value: {value}")

sys.exit()
"""

## No odd wrapping at this stage:
## print( f"message (how are the headers wrapped?):\n{message}\n" )
## sys.exit()



body_text = None

if message.is_multipart():
	## print( f"MULTI-PART!" )
	for part in message.iter_parts():
		## print( f"content-type: {part.get_content_type()}" )
		if part.get_content_type() == "text/plain":
			body_text = part.get_payload(decode=True).decode(
				part.get_content_charset()
				)
			break



subject_new = None

if body_text:
	## Parse giant string into lines at line feeds, rejecting blanks:
	result = [line for line in body_text.strip().split("\n") if line]
	## Grab the Chinese and jyutping portions:
	subject_new = f"{result[2].strip()}: {result[3].strip()}"
else:
	print( f"No plain text message body found" )
	sys.exit()


## Parse their stupid yank date format and make ISO:
msg_date = message['subject'].strip().split()[-1].split("/")


## Gets wrapped during writing of output...
subject_new += (
	f" (Cantonese Word of the Day "
	f"{msg_date[2].strip()}/{msg_date[0].strip()}/{msg_date[1].strip()})"
	)

print( f"Subject FIXED: {subject_new}" )


## Got error when trying to assign new value to message["subject"]:
## ValueError: There may be at most 1 subject headers in a message
del message['Subject']
message['Subject'] = subject_new



## Store output in ../new IMAP folder, it gets picked up by Dovecot
## and moved to cur pretty quickly:
msg_file_output = f"../new/{msg_file_output}"

"""
## Now an invalid test, since output goes to ../new and IMAP status flags removed
if exists(msg_file_output):
	print( "ERROR\n"
		"-----\n"
		f"Output file \"{msg_file_output}\" exists, cannot overwrite"
		)
	sys.exit()
"""



## Output as "string":
## with open(f"output_message.eml", "wb") as fp_out:
##
## with open(f"../new/{msg_file_output}", "wb") as fp_out:
with open(msg_file_output, "wb") as fp_out:

## with open(f"../new/output_message.eml", "wb", encoding="utf-8") as fp_out:
## Output as "bytes":
## with open("output_message.eml", "wb") as fp_out:
## with open(msg_file_input, "wb") as fp_out:
	## Must be BYTES:
	## TypeError: a bytes-like object is required, not 'EmailMessage'
	fp_out.write(message.as_bytes())
	##
	## UNLESS "w" instead of "wb" for output mode:
	## fp_out.write( str(message) )
	## fp_out.write( message.as_string() )

	## This does not seem to be critical but is a good idea:
	chown(msg_file_output, "vmail", "vmail")
