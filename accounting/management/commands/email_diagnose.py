# accounting/management/commands/email_diagnose.py
"""
Diagnose the outgoing email path — end to end, from the same box that
serves the site.

Why this exists
---------------
"OTP not received" has four very different causes and they look identical
from the outside:

  1. The TCP connection to the relay never opens (firewall / blocked port).
     Render's free tier blocks SMTP 25/465/587 and DROPS the packets, so
     Django hangs in connect() until timeout. Nothing is logged by Brevo
     because Brevo never saw a connection.
  2. The relay rejects our credentials (wrong SMTP key, or an API key was
     pasted where an SMTP key belongs).
  3. The relay accepts the message but rejects the SENDER (DEFAULT_FROM_EMAIL
     is not a verified sender in the Brevo account).
  4. It is delivered and lands in spam (DKIM/SPF not set up on the domain).

This command tells you which one, in that order, without sending anything
until you explicitly ask it to.

Usage
-----
    python manage.py email_diagnose                 # config + TCP reachability
    python manage.py email_diagnose --send you@x.com  # also send a real test
"""

import smtplib
import socket
import ssl
import time

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand

from accounting.utils.company_email import get_from_email


# Ports worth probing. 2525 is the one that works on Render's free tier.
CANDIDATE_PORTS = (2525, 587, 465)


class Command(BaseCommand):
    help = "Diagnose outgoing email: config, TCP reachability, then an optional real send."

    def add_arguments(self, parser):
        parser.add_argument(
            '--send', metavar='ADDRESS', default=None,
            help='Actually send a test message to this address.',
        )
        parser.add_argument(
            '--timeout', type=int, default=15,
            help='Socket timeout in seconds (default 15).',
        )

    def handle(self, *args, **options):
        timeout = options['timeout']
        self.stdout.write(self.style.MIGRATE_HEADING('\n1. CONFIGURATION'))
        self._show_config()

        # The HTTPS API path has no SMTP port and no IP allowlist, so the
        # whole TCP/AUTH probe below is meaningless for it. Report and stop.
        if 'anymail' in settings.EMAIL_BACKEND:
            self.stdout.write(self.style.MIGRATE_HEADING('\n2. TRANSPORT'))
            self.stdout.write(self.style.SUCCESS(
                '  Using the Brevo HTTPS API (port 443).\n'
                '  No SMTP port involved, so Render\'s SMTP block and Brevo\'s\n'
                '  IP allowlist both do not apply. This is the reliable path.'
            ))
            if options['send']:
                self.stdout.write(self.style.MIGRATE_HEADING('\n3. REAL SEND'))
                self._send_test(options['send'])
            else:
                self.stdout.write(
                    '\nSkipped the real send. Re-run with '
                    '--send you@example.com to test delivery.\n'
                )
            return

        if settings.EMAIL_BACKEND.endswith('console.EmailBackend'):
            self.stdout.write(self.style.MIGRATE_HEADING('\n2. TRANSPORT'))
            self.stdout.write(self.style.WARNING(
                '  Using the CONSOLE backend (local development).\n'
                '  No email actually leaves this machine — OTPs are printed\n'
                '  to the runserver output instead. That is expected locally;\n'
                '  on Render, DEBUG must be False and BREVO_API_KEY set.'
            ))
            return

        self.stdout.write(self.style.MIGRATE_HEADING('\n2. TCP REACHABILITY'))
        working = self._probe_ports(timeout)

        self.stdout.write(self.style.MIGRATE_HEADING('\n3. SMTP AUTH'))
        self._probe_auth(working, timeout)

        if options['send']:
            self.stdout.write(self.style.MIGRATE_HEADING('\n4. REAL SEND'))
            self._send_test(options['send'])
        else:
            self.stdout.write(
                '\nSkipped the real send. Re-run with '
                '--send you@example.com to test delivery.\n'
            )

    # ------------------------------------------------------------------
    def _show_config(self):
        from_email = get_from_email()
        anymail = getattr(settings, 'ANYMAIL', {}) or {}
        api_key = anymail.get('BREVO_API_KEY', '')
        rows = [
            ('EMAIL_BACKEND', settings.EMAIL_BACKEND),
            ('EMAIL_HOST', getattr(settings, 'EMAIL_HOST', '(unset)')),
            ('EMAIL_PORT', getattr(settings, 'EMAIL_PORT', '(unset)')),
            ('EMAIL_USE_TLS', getattr(settings, 'EMAIL_USE_TLS', '(unset)')),
            ('EMAIL_USE_SSL', getattr(settings, 'EMAIL_USE_SSL', '(unset)')),
            ('EMAIL_TIMEOUT', getattr(settings, 'EMAIL_TIMEOUT', '(unset)')),
            ('EMAIL_HOST_USER', getattr(settings, 'EMAIL_HOST_USER', '') or '(EMPTY!)'),
            ('SMTP key set', 'yes' if getattr(settings, 'EMAIL_HOST_PASSWORD', '') else 'NO — this alone breaks auth'),
            ('BREVO_API_KEY set', 'yes' if api_key else 'no'),
            ('DEFAULT_FROM_EMAIL', getattr(settings, 'DEFAULT_FROM_EMAIL', '') or '(empty)'),
            ('Resolved sender', from_email or '(EMPTY — Brevo will reject the message)'),
        ]
        for key, value in rows:
            self.stdout.write(f'  {key:<22} {value}')

        port = getattr(settings, 'EMAIL_PORT', None)
        if ('smtp' in settings.EMAIL_BACKEND
                and port in (25, 465, 587)):
            self.stdout.write(self.style.WARNING(
                f'\n  WARNING: port {port} is blocked for outbound SMTP on '
                f'Render FREE web services. Use 2525.'
            ))

    # ------------------------------------------------------------------
    def _probe_ports(self, timeout):
        """Try a bare TCP connect to each candidate port. Returns the first
        port that opens, or None."""
        host = getattr(settings, 'EMAIL_HOST', '')
        if not host:
            self.stdout.write(self.style.ERROR('  No EMAIL_HOST configured.'))
            return None

        working = None
        for port in CANDIDATE_PORTS:
            started = time.time()
            try:
                with socket.create_connection((host, port), timeout=timeout):
                    elapsed = time.time() - started
                    self.stdout.write(self.style.SUCCESS(
                        f'  {host}:{port:<5} OPEN   ({elapsed:.2f}s)'
                    ))
                    if working is None:
                        working = port
            except socket.timeout:
                self.stdout.write(self.style.ERROR(
                    f'  {host}:{port:<5} TIMEOUT after {timeout}s '
                    f'— packets dropped (firewall). This is the Render symptom.'
                ))
            except OSError as exc:
                self.stdout.write(self.style.ERROR(
                    f'  {host}:{port:<5} FAILED  {type(exc).__name__}: {exc}'
                ))

        configured = getattr(settings, 'EMAIL_PORT', None)
        if working and configured != working:
            self.stdout.write(self.style.WARNING(
                f'\n  Configured port {configured} is not reachable, but '
                f'{working} is. Set EMAIL_PORT={working}.'
            ))
        elif working:
            self.stdout.write(self.style.SUCCESS(
                f'\n  Configured port {configured} is reachable.'
            ))
        else:
            self.stdout.write(self.style.ERROR(
                '\n  No candidate port opened. Outbound SMTP is blocked from '
                'this host entirely — move to a paid instance type or switch '
                'to an HTTPS email API.'
            ))
        return working

    # ------------------------------------------------------------------
    def _probe_auth(self, port, timeout):
        """Log in without sending. Distinguishes bad credentials from a
        blocked port."""
        if not port:
            self.stdout.write('  Skipped — no reachable port.')
            return

        host = settings.EMAIL_HOST
        user = getattr(settings, 'EMAIL_HOST_USER', '')
        password = getattr(settings, 'EMAIL_HOST_PASSWORD', '')

        if not user or not password:
            self.stdout.write(self.style.ERROR(
                '  Skipped — BREVO_HOST_USER / BREVO_SMTP_KEY are empty.'
            ))
            return

        try:
            if port == 465:
                server = smtplib.SMTP_SSL(host, port, timeout=timeout,
                                          context=ssl.create_default_context())
            else:
                server = smtplib.SMTP(host, port, timeout=timeout)
                server.ehlo()
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
            server.login(user, password)
            server.quit()
            self.stdout.write(self.style.SUCCESS(
                '  AUTH OK — credentials accepted.'
            ))
        except smtplib.SMTPAuthenticationError as exc:
            detail = (exc.smtp_error.decode(errors="replace")
                      if isinstance(exc.smtp_error, bytes) else exc.smtp_error)
            self.stdout.write(self.style.ERROR(
                f'  AUTH REJECTED — {exc.smtp_code}: {detail}'
            ))
            if 'Unauthorized IP' in str(detail):
                self.stdout.write(self.style.ERROR(
                    '\n  THIS IS THE "OTP NOT SENDING" CAUSE.\n'
                    '  Brevo only accepts SMTP from allowlisted IPs, and this\n'
                    '  host is not on the list. Render\'s egress IPs are not\n'
                    '  stable, so allowlisting them is a losing game.\n'
                    '\n  Fix: stop using SMTP. Create an API key in Brevo\n'
                    '  (SMTP & API > API Keys > Generate a new API key) and\n'
                    '  set BREVO_API_KEY in the environment. settings.py then\n'
                    '  switches to the HTTPS API on port 443, which has no IP\n'
                    '  allowlist and is not affected by Render\'s SMTP block.'
                ))
            else:
                self.stdout.write(
                    '  Brevo needs an SMTP KEY here, not an API key. '
                    'Generate one at Brevo > SMTP & API > SMTP.'
                )
        except Exception as exc:
            self.stdout.write(self.style.ERROR(
                f'  AUTH FAILED — {type(exc).__name__}: {exc}'
            ))

    # ------------------------------------------------------------------
    def _send_test(self, address):
        sender = get_from_email()
        if not sender:
            self.stdout.write(self.style.ERROR(
                '  No sender address. Set DEFAULT_FROM_EMAIL or fill the '
                'company email in Staff Settings.'
            ))
            return
        try:
            sent = send_mail(
                subject='Test email from your shop',
                message=(
                    'If you are reading this, the outgoing email path works '
                    'end to end. OTP delivery uses the same route.'
                ),
                from_email=sender,
                recipient_list=[address],
                fail_silently=False,
            )
            if sent:
                self.stdout.write(self.style.SUCCESS(
                    f'  Handed to the relay for {address}. '
                    f'Check inbox AND spam.'
                ))
                self.stdout.write(
                    '  If it is not in either, the sender address is probably '
                    'not verified in Brevo (Senders & IP > Senders).'
                )
        except Exception as exc:
            self.stdout.write(self.style.ERROR(
                f'  SEND FAILED — {type(exc).__name__}: {exc}'
            ))
