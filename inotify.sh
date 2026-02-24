#!/usr/bin/env bash

## NOTE: this will change when I migrate servers, switching message storage
## from Maildir to Maildir...:LAYOUT=fs
##
## IMAP_FOLDER="/home/vmail/bclug.ca/admin/email/.INBOX.Cantonese WotD.raw/cur/"
IMAP_FOLDER="/home/vmail/bclug.ca/admin/INBOX/Cantonese WotD/raw/cur/"

## SCRIPT=/home/uid1/Projects/cantonese-WotD/email_Cantonese_Word_of_the_Day.py
SCRIPT=/home/uid1/Projects/Cantonese_Word_of_the_Day/email_Cantonese_Word_of_the_Day.py

echo "Watching ${IMAP_FOLDER}"
echo "On move (or create?) launch ${SCRIPT}"
/usr/bin/inotifywait		\
	--monitor				\
	--event move			\
	--event create			\
	--format "%w%f"			\
	"${IMAP_FOLDER}"	|	\
	while read email ; do	\
		echo "NEW FILE:${email}";	\
		/usr/bin/python3 "${SCRIPT}" "${email}" ;	\
	done
