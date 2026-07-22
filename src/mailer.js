'use strict';

/*
 * Email delivery via nodemailer.
 *
 * If SMTP_* environment variables are set, real email is sent. Otherwise the
 * message is logged to the console and the app keeps working — every contact
 * submission is ALWAYS stored in the database regardless, so nothing is lost.
 */

const nodemailer = require('nodemailer');

let transporter = null;
const enabled = !!(process.env.SMTP_HOST && process.env.SMTP_USER && process.env.SMTP_PASS);

if (enabled) {
  transporter = nodemailer.createTransport({
    host: process.env.SMTP_HOST,
    port: Number(process.env.SMTP_PORT || 587),
    secure: String(process.env.SMTP_SECURE || 'false') === 'true',
    auth: { user: process.env.SMTP_USER, pass: process.env.SMTP_PASS },
  });
}

async function sendContactNotification(msg, toAddress) {
  const to = toAddress || process.env.CONTACT_TO || 'wrrf.info@wrrf.org';
  const subject = `[Website: ${msg.topic || 'Message'}] ${msg.subject || 'New message'}`;
  const text =
    `New message from the WRRF website contact form:\n\n` +
    `Name: ${msg.name}\n` +
    `Email: ${msg.email}\n` +
    (msg.team ? `Team/Org: ${msg.team}\n` : '') +
    `Topic: ${msg.topic || ''}\n\n` +
    `${msg.message}\n`;

  if (!enabled) {
    console.log('\n[mailer] SMTP not configured — message stored only. Would have emailed:');
    console.log('  to:', to, '| subject:', subject);
    return { delivered: false };
  }

  try {
    await transporter.sendMail({
      from: process.env.SMTP_FROM || process.env.SMTP_USER,
      to,
      replyTo: msg.email,
      subject,
      text,
    });
    return { delivered: true };
  } catch (err) {
    console.error('[mailer] send failed:', err.message);
    return { delivered: false, error: err.message };
  }
}

module.exports = { sendContactNotification, mailEnabled: enabled };
