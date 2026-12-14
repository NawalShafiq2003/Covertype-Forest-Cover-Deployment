<?php
declare(strict_types=1);

require __DIR__ . '/../src/CovertypeModel.php';

ini_set('serialize_precision', '-1');   // shortest exact float output in JSON
ini_set('display_errors', '0');

function send(int $status, array $body): never
{
    http_response_code($status);
    header('Content-Type: application/json');
    echo json_encode($body, JSON_UNESCAPED_SLASHES);
    exit;
}

$path   = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
$modelDir = getenv('MODEL_DIR') ?: dirname(__DIR__) . '/models';

try {
    $model = new CovertypeModel($modelDir);

    if ($path === '/health') {
        $method === 'GET' || send(405, ['error' => 'Method not allowed']);
        send(200, ['status' => 'ok', 'features' => count($model->features()), 'task' => $model->task()]);
    }

    if ($path === '/predict') {
        $method === 'POST' || send(405, ['error' => 'Method not allowed']);
        $obj = json_decode((string)file_get_contents('php://input'), false);
        if (!($obj instanceof stdClass)) {
            send(400, ['error' => 'Expected a JSON object']);
        }
        $data = get_object_vars($obj);
        $features = $model->features();
        $missing = array_values(array_diff($features, array_keys($data)));
        $extra   = array_values(array_diff(array_keys($data), $features));
        if ($missing || $extra) {
            send(400, ['error' => 'Input schema mismatch', 'missing' => $missing, 'extra' => $extra]);
        }
        $problem = $model->validate($data);
        if ($problem !== null) {
            send(400, ['error' => 'Invalid input', 'detail' => $problem]);
        }
        send(200, $model->predict($data));
    }

    send(404, ['error' => 'Not found']);
} catch (Throwable $e) {
    error_log('Prediction failed: ' . $e->getMessage());
    send(500, ['error' => 'Prediction processing failed']);
}
