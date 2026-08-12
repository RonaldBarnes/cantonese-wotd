
"""
  Rewrite Subject of Cantonese Word of the Day email to include jyutping.
"""

import logging
logging.basicConfig(
  ## level=logging.DEBUG,
  level=logging.INFO,
  ## level=logging.WARNING,
  ## level=logging.ERROR,
  ## level=logging.CRITICAL,
  format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt="%Y-%m-%d %H:%M:%S"
  )

import re
## Exit cleanly, and check for venv if Milter not found and venv not activated:
import os

## import Milter, and if first attempt fails, check for ./venv and try that:
try:
  import Milter
except ModuleNotFoundError as e:
  logging.error("Module Milter not found, checking for ./venv")
  if os.path.exists("./venv/lib/") and os.path.isdir("./venv/lib/"):
    try:
      dirs = os.listdir("./venv/lib/")
      if len(dirs) != 1:
        raise Error("Cannot file Milter and cannot find venv in ./venv/lib/")
    except Exception as e:
      logging.critical( f"os.listdir() failed: found ./venv/lib/ but...empty?")
      logging.critical( f"ERROR is {e}")
      os._exit(6)	## Not Installed per `systemd-anylyze exit-status`

    try:
      import sys
      sys.path.append( f"./venv/lib/{dirs[0]}/site-packages/")
      logging.debug( f"Checking ./venv/lib/{dirs[0]}/site-packages/ for Milter")
      import Milter
      logging.warning( f"Milter found in ./venv/lib/{dirs[0]}/site-packages/")
    except Exception as e:
      logging.critical( f"Milter module not found (try `pip install pymilter`)")
      logging.critical(e)
      os._exit(6)	## Not Installed per `systemd-anylyze exit-status`

## Threading helps responsiveness and allows signal catching:
import threading

## Catch exit signals and remove socket before exiting:
import signal

from time import sleep



from email.parser import BytesParser
## from email.parser import Parser
from email.policy import default

## Force Subject to UTF-8 and base64 encoded, as subject shows gibberish
## as of 2026/July, i.e.:
## å£æ¸´: hau2 hot3 (Cantonese Word of the Day 2026/07/30)
## Should be:
## 口渴: hau2 hot3 (Cantonese Word of the Day 2026/07/30)
from base64 import b64encode







## Handle socket file or TCP port:
## SOCKET_FILE = "/var/spool/postfix/cantonese-milter.sock"
## Change order or comment out unused version...
SOCKET = {
  "location": "/var/spool/postfix/cantonese-milter.sock",
  "is_file": True,
  }
SOCKET = {
  "location": "inet:54321@0.0.0.0",
  "is_file": False,
  }

if SOCKET["is_file"]:
	## Need to chown and chmod the socket:
	import stat
	from pwd import getpwnam


## Actions to take while analyzing helo:
ACTIONS = {
	"match_true": {
		"add_header": False,
		},
	"match_false": {
		"add_header": True,
		"quarantine": False,
		"reject": False,
		},
	}

CANTONESE_MILTER_HEADER = "X-cantonese-MILTER-rewritten"



def chown_socket():
	## Skip this if TCP port instead of socket file:
	if not SOCKET["is_file"]:
		return

	"""
		Change owner of socket to postfix.
	"""

	logging.debug( f"chown_socket()")

	try:
		uid = getpwnam("postfix").pw_uid
		gid = getpwnam("postfix").pw_gid

		os.chown(SOCKET["location"], uid, gid)

		logging.debug( f"Changed owner: {SOCKET['location']} to postfix {uid}:{gid}")

	except KeyError as e:
		logging.critical( f"ERROR getting user postfix: {e}")
		cleanup_socket()
		os._exit(217)	## User per `systemd-anylyze exit-status`
	except Exception as e:
		logging.critical( f"ERROR getting user postfix: {type(e).__name__}")
		cleanup_socket()
		os._exit(217)	## User per `systemd-anylyze exit-status`

	file_perms()



def file_perms():
	if not SOCKET["is_file"]:
		return

	logging.debug( f"file_perms()")

	try:
		os.chmod(SOCKET["location"], stat.S_IRUSR | stat.S_IWUSR)
		file_mode = os.stat(SOCKET["location"]).st_mode

		perms = [
			"s" if stat.S_ISSOCK( os.stat(SOCKET["location"]).st_mode) else "?",
			"r" if file_mode & stat.S_IRUSR else "-",
			"w" if file_mode & stat.S_IWUSR else "-",
			"x" if file_mode & stat.S_IXUSR else "-",
			"r" if file_mode & stat.S_IRGRP else "-",
			"w" if file_mode & stat.S_IWGRP else "-",
			"x" if file_mode & stat.S_IXGRP else "-",
			"r" if file_mode & stat.S_IROTH else "-",
			"w" if file_mode & stat.S_IWOTH else "-",
			"x" if file_mode & stat.S_IXOTH else "-",
			]

		logging.info( f"{''.join(perms)} postfix {SOCKET['location']}")

	except FileNotFoundError:
		logging.critical( f"ERROR: {SOCKET['location']} not found")
		os._exit(233)	## RUNTIME_DIRECTORY  per `systemd-anylyze exit-status`

	except Exception as e:
		logging.critical( f"ERROR setting perms on {SOCKET['location']}: {e}")
		cleanup_socket()
		os._exit(233)	## RUNTIME_DIRECTORY  per `systemd-anylyze exit-status`






class CantoneseMilter(Milter.Base):
  def __init__(self):
    ## logging.debug( f"class CantoneseMilter __init__()")
    super().__init__()
    self.msg_body = b""
    self.subject = ""
    self.fromOK = False
    self.all_headers = ""


  ## Leaving here for indication of activity:
  def connect(self, hostname, family, host_addr_port):
    ## if family==socket.AF_INET:
    ##  ipaddress, port = hostaddr
    ##elif family==socket.AF_INET6:
    ##  ip6address, port, flowinfo, scopeid = hostaddr
    ##elif family==socket.AF_UNIX:
    ##  socketpath = hostaddr

    ## postfix/smtpd[1337438]: lost connection after CONNECT from unknown[unknown]
    ##     f"connect() hostname:{hostname} "
    ## TypeError: 'NoneType' object is not subscriptable
    ## Catch the following for host_addr_port not being the expected tuple:
    ## except TypeError:
    try:
        logging.debug(
          f"connect() hostname:{hostname} "
          ## f"family:{family} "
          f"{host_addr_port[0]}:{host_addr_port[1]}"
          )
    except Exception as e:
        logging.warning(
          f"connect() hostname:{hostname} "
          ## f"family:{family} "
          f"{host_addr_port} (UNKNOWN? Not an (IP,port) tuple? {e})"
          )

    return Milter.CONTINUE




  def envfrom(self, f, *str):
    ## Only rewrite Subject if From: is alerts@cantoneseclass101.com (?)
    ## logging.debug( f"envfrom() FROM: {f}")
    if (
      ## Testing via telnet:
      f.casefold().find("canto") >= 0
      or
      ## envfrom(): bounce_*@languagepod101.com
      f.casefold().find("languagepod101.com") >= 0
      or
      ## From: alerts@cantoneseclass101.com
      f.casefold().find("cantoneseclass101.com") >= 0

      ## From: ME, TESTING!
      ## or
      ## f.casefold().find("@bclug.ca") >= 0
      ):
      logging.debug( f"envfrom({f})")
      self.from_addr = f
      self.fromOK = True
    return Milter.CONTINUE



  ## def envrcpt(self, to, *str):
  ##  return Milter.CONTINUE



  def header(self, field, value):
    ## logging.debug( f"header() {field}: {value}")
    ## if field.casefold().find("subject") >= 0:
    if field == "Subject" and self.fromOK:
      logging.debug( f"header() {field}: {value}")
      self.subject = value

    ## self.all_headers += f"{field}: {value}"
    return Milter.CONTINUE


  ## def eoh(self):
    ## logging.debug( f"eoh() End Of Headers")
  ##  return Milter.CONTINUE




  def body(self, chunk):
    if self.fromOK:
      logging.debug( f"body() CHUNK...")
      self.msg_body += chunk
    return Milter.CONTINUE





  ##############################
  def eom(self):
    ## logging.debug( f"eom() type(self.msg_body):\n{type(self.msg_body)}")
    ## logging.debug( f"eom() self.msg_body:\n{self.msg_body}")
    if self.fromOK:
      logging.debug( f"eom() self.subject: {self.subject}")
      logging.debug( f"eom() End Of Message self.from_addr: {self.from_addr}")
      ## DO WORK HERE! rewrite Subject:
      if len(self.subject) == 0:
        logging.debug( f"EMPTY SUBJECT: return CONTINUE now")
        return Milter.CONTINUE
      self.rewrite_subject(self.msg_body)
      ## Done
    ## else:
    ##  logging.debug( f"eom() NO self.from_addr.find('canto') !!!")

    return Milter.CONTINUE



  def abort(self):
    logging.debug( f"abort() Abnormal connection termination")
    return Milter.CONTINUE

  ##
  ## def close(self):
    ## logging.debug( f"close() Connection closed")
  ##  return Milter.CONTINUE



  #########################################
  def rewrite_subject(self, email_message):
    logging.debug( f"rewrite_subject()")
    body_text = None
    ## logging.debug( f"email_message:\n{email_message}")
    message = BytesParser(policy=default).parsebytes(email_message)


    content_type = message.get_content_type()
    logging.debug(f"PARSED MESSAGE Content-Type: {content_type}")
    """
    try:
      test_msg = BytesParser(policy=default).parsebytes(
        f"{self.all_headers}\n{email_message}"
        )
      logging.debug( f"FULL MESSAGE Content-Type: {test_msg.get_content_type()}")
      logging.debug( f"FULL MESSAGE multipart?: {test_msg.is_multipart()}")
    except Exception as e:
      logging.debug( f"FULL MESSAGE Content-Type: error detecting: {e}")
    """

    if content_type == "text/plain":
      body_text = message.get_payload(decode=True).decode(
        message.get_content_charset() or "utf-8"
        )

##    content_type = email_message.get_content_type()
##    logging.debug(f"RAW MESSAGE Content-Type: {content_type}")

##    if not message.is_multipart():
##      logging.debug( f"NOT MULTIPART, return now")
##      return Milter.CONTINUE

##    logging.debug( f"MULTI-PART!" )
##    for part in message.iter_parts():
##      logging.debug( f"content-type: {part.get_content_type()}" )
##      if part.get_content_type() == "text/plain":
##        body_text = part.get_payload(decode=True).decode(
##          part.get_content_charset()
##          )
##      break


    to_orig = None
    subject_new = ""

    if not body_text:
      print( f"No plain text message body found" )
      os._exit(1)

    logging.debug( f"BODY DECODED, length:{len(body_text)}")

    ## Parse giant string into lines at line feeds, rejecting blanks:
    msg_text_array = [line.strip() for line in body_text.strip().split("\r\n")
      if line.strip()
      ]
    logging.debug( f"msg_text_array:\n{msg_text_array[2:15]}")

    ## Grab the Chinese and jyutping portions:
    try:
      ## Find "What Does This Word Mean?", then process lines that follow:
      msg_start_index = next(( i for i,item in enumerate(msg_text_array)
        if re.search("What Does This Word Mean?", item)), None)

      ## Thunderbird Android now shows gibberish as of 2026/July
      ## Must explicitely specify encoding for Kanji
      ## format is: =?UTF-8?B?$base64-encoded-kanji?=: jyutping ...
      ##
      ## NOTE: final .decode() is from bytes to string
      subject_new = f'=?UTF-8?B?{b64encode( msg_text_array[msg_start_index + 1].encode("utf-8") ).decode()}?='

      logging.debug(f"{subject_new}: {msg_text_array[msg_start_index + 2]}")
      subject_new += ": " + msg_text_array[msg_start_index + 2]
      ##
      ## Non-encoded version, worked for 2025-2026 August:
      ## subject_new = ": ".join(msg_text_array[msg_start_index + 1 : msg_start_index + 3])

      logging.debug( f"NEW SUBJECT, unfinished: {subject_new}")
    except Exception as e:
      logging.debug( f"{e}")
      logging.debug( f"Trying to find key phrase 'What Does This Word Mean?'")
      os._exit(1)

    ## Parse their stupid yank date format and make ISO:
    ## From mm/dd/yyyy to yyyy/mm/dd:
    ## split()[-1] means LAST item split on whitespace,
    ##  which then is split on "/":
    msg_date = self.subject.strip().split()[-1].split("/")


    logging.debug(f"msg_date: {msg_date}")

    month, day, year = msg_date;
    ## month, day, year = int(month), int(day), int(year)
    ## print(f"Year: {year} month: {month} day: {day} type(year): {type(year)}")

    try:
      if int(year) < int(month) or int(year) < int(day):
        raise ValueError(
          f"ERROR parsing date: "
          f"      year < month: {year} < {month} or "
          f"      year < day:   {year} < {day}"
          )
    except ValueError:
      print( f"ERROR: date string parse failed: yyyy/mm/dd: {year}/{month}/{day}")
      os._exit(1)


    ## Gets wrapped during writing of output...
    subject_new += (
      f" (Cantonese Word of the Day "
    ##  f"{msg_date[2].strip()}/{msg_date[0].strip()}/{msg_date[1].strip()})"
      f"{year.strip()}/{month.strip()}/{day.strip()})"
      )

    logging.info( f"Subject FIXED: {subject_new}" )

    ## os._exit(1)


    ## chgheader(self, field, idx, value)
    self.chgheader("subject", 0, subject_new)

    self.chgheader("to", 0, "cc@bclug.ca")




def cleanup_socket():
  if not SOCKET["is_file"]:
    return

  try:
    os.remove(SOCKET["location"])
    logging.info( f"Removed socket file {SOCKET['location']}")
  except FileNotFoundError:
    logging.error( f"File not found: {SOCKET['location']}")
  except PermissionError:
    logging.error( f"Permission denied to remove {SOCKET['location']}")
  except OSError as e:
    logging.critical( f"ERROR removing socket file {SOCKET['location']}: {e}")
  except Exception as e:
    logging.critical( f"ERROR removing socket file {SOCKET['location']}: {e}")




def signal_handler(sig_num, frame):
  sig_name =                                            \
    "SIGHUP / Hangup"     if sig_num ==  1        else  \
    "SIGINT / CTRL+C"     if sig_num ==  2        else  \
    "SIGQUIT / Quit"      if sig_num ==  3        else  \
    "SIGILL / Illegal"    if sig_num ==  4        else  \
    "SIGTRAP / Trap"      if sig_num ==  5        else  \
    "SIGABRT / Abort"     if sig_num ==  6        else  \
    "SIGUSR1 / User1"     if sig_num == 10        else  \
    "SIGTERM / Terminate" if sig_num == 15        else  \
    "SIGPWR / Power"      if sig_num == 30        else  \
    "Unknown signal"

  logging.warning( f"Caught signal {sig_name} ({sig_num})")

  cleanup_socket()
  ## Exit success code unless SIGUSR1, which systemd unit file will
  ## see as success (SuccessExitStatus=10) and restart:
  os._exit(signal.SIGUSR1 if sig_num == signal.SIGUSR1 else 0)




def run_milter():
	logging.debug( f"run_milter() Starting...")
	logging.info( f"Listening on {SOCKET['location']}")

	try:
		Milter.factory = CantoneseMilter
		## Milter.runmilter("CantoneseMilter", SOCKET_FILE, 10)
		Milter.runmilter(
			"CantoneseMilter",
			socketname=SOCKET["location"],
			timeout=10
			)
		logging.info( f"Listening on socket {SOCKET['location']}")
	except Exception as e:
		logging.critical( f"ERROR: cannot run milter at {SOCKET['location']}: {e}")
		os._exit(255)




def main():
	logging.debug("main()")

	## Hangup (with systemd RestartForceExitStatus (?) = 1, can restart on HUP:
	signal.signal(signal.SIGHUP, signal_handler)
	## Catch CTRL+C signal:
	signal.signal(signal.SIGINT, signal_handler)
	## Catch SIGQUIT:
	signal.signal(signal.SIGQUIT, signal_handler)
	## ILLegal op:
	signal.signal(signal.SIGILL, signal_handler)
	## SIGTRAP (need this?)
	signal.signal(signal.SIGTRAP, signal_handler)
	## Abort:
	signal.signal(signal.SIGABRT, signal_handler)
	## User 1: We'll define as "restart":
	signal.signal(signal.SIGUSR1, signal_handler)
	## Terminate
	signal.signal(signal.SIGTERM, signal_handler)
	##
	## signal.signal(signal.SIGCONT, signal_handler)
	## ERROR on this SIGSTOP: OSError: [Errno 22] Invalid argument
	## CANNOT be caught, STOPS (pauses) the systemd service!
	## Resume systemd service via SIGCONT
	## signal.signal(signal.SIGSTOP, signal_handler)
	signal.signal(signal.SIGPWR, signal_handler)


	## Sanity check on actions:
	if ACTIONS["match_false"]["quarantine"] and ACTIONS["match_false"]["reject"]:
		logging.critical("Cannot reject AND quarantine; must choose one")
		cleanup_socket()
		os._exit(99)


	milter_thread = threading.Thread(target=run_milter)
	milter_thread.start()

	sleep(1)
	chown_socket()

	milter_thread.join()


if __name__ == "__main__":
	main()

