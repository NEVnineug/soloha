<?php
/**
 * SOLOHA — lead endpoint.
 * Receives JSON from the site forms and forwards the lead to Telegram and/or e-mail.
 * Configure in api/config.php (copy from config.example.php). Never commit real tokens.
 */
declare(strict_types=1);
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');

function out(int $code, array $body): void { http_response_code($code); echo json_encode($body); exit; }

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') { out(405, ['ok' => false, 'error' => 'method']); }

$cfgFile = __DIR__ . '/config.php';
$cfg = file_exists($cfgFile) ? (require $cfgFile) : [];
$cfg += ['telegram_token' => '', 'telegram_chat_id' => '', 'mail_to' => '', 'mail_from' => 'no-reply@soloha.ua', 'rate_limit_per_hour' => 20];

$raw = file_get_contents('php://input', false, null, 0, 20000);
$in = json_decode($raw ?: '', true);
if (!is_array($in)) { out(400, ['ok' => false, 'error' => 'bad json']); }

$data = is_array($in['data'] ?? null) ? $in['data'] : [];
$phone = preg_replace('/\D+/', '', (string)($data['phone'] ?? ''));
if (strlen($phone) < 10 || strlen($phone) > 12) { out(422, ['ok' => false, 'error' => 'phone']); }
if (!empty($data['website'])) { out(200, ['ok' => true]); } // honeypot

// simple per-IP rate limit
$ip = $_SERVER['REMOTE_ADDR'] ?? '0';
$rlFile = sys_get_temp_dir() . '/soloha_rl_' . md5($ip);
$prev = file_exists($rlFile) ? file($rlFile, FILE_IGNORE_NEW_LINES) : [];
$hits = array_values(array_filter(array_map('intval', $prev ?: []), fn($t) => $t > time() - 3600));
if (count($hits) >= (int)$cfg['rate_limit_per_hour']) { out(429, ['ok' => false, 'error' => 'rate']); }
$hits[] = time();
file_put_contents($rlFile, implode("\n", $hits));

$clean = fn($s) => mb_substr(trim(strip_tags((string)$s)), 0, 3000);
$text = $clean($in['text'] ?? '');
$utm = is_array($in['utm'] ?? null) ? $in['utm'] : [];
if ($utm) { $text .= "\nUTM: " . $clean(http_build_query($utm, '', ', ')); }

$sent = false;
if ($cfg['telegram_token'] && $cfg['telegram_chat_id'] && function_exists('curl_init')) {
  $ch = curl_init('https://api.telegram.org/bot' . $cfg['telegram_token'] . '/sendMessage');
  curl_setopt_array($ch, [CURLOPT_POST => true, CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 8,
    CURLOPT_POSTFIELDS => ['chat_id' => $cfg['telegram_chat_id'], 'text' => $text, 'disable_web_page_preview' => 'true']]);
  $res = curl_exec($ch);
  $code = curl_getinfo($ch, CURLINFO_HTTP_CODE);
  curl_close($ch);
  $sent = ($res !== false && $code === 200);
}
if ($cfg['mail_to']) {
  $subject = '=?UTF-8?B?' . base64_encode('Заявка з сайту: ' . $clean($in['type'] ?? 'лід')) . '?=';
  $headers = "From: {$cfg['mail_from']}\r\nContent-Type: text/plain; charset=utf-8";
  $sent = mail($cfg['mail_to'], $subject, $text, $headers) || $sent;
}
// local log as a safety net (protected by .htaccess)
file_put_contents(__DIR__ . '/leads.log', date('c') . "\n" . $text . "\n-----\n", FILE_APPEND | LOCK_EX);

if (!$sent && ($cfg['telegram_token'] || $cfg['mail_to'])) { out(502, ['ok' => false, 'error' => 'delivery']); }
out(200, ['ok' => true]);
