<?php
header('Content-Type: application/json');

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    echo json_encode(['success' => false, 'message' => 'Use POST to send image data.']);
    exit;
}

$imageData = $_POST['image'] ?? '';
$name = $_POST['name'] ?? 'php_user';

if (!$imageData) {
    echo json_encode(['success' => false, 'message' => 'No image data received.']);
    exit;
}

if (preg_match('/^data:image\/[^;]+;base64,/', $imageData)) {
    $imageData = substr($imageData, strpos($imageData, ',') + 1);
}

$image = base64_decode($imageData);
if ($image === false) {
    echo json_encode(['success' => false, 'message' => 'Failed to decode image.']);
    exit;
}

$uploadDir = __DIR__ . '/uploads';
if (!is_dir($uploadDir)) {
    mkdir($uploadDir, 0777, true);
}

$safeName = preg_replace('/[^a-zA-Z0-9_-]/', '_', substr($name, 0, 20));
$filename = $uploadDir . '/' . $safeName . '_' . time() . '.jpg';
file_put_contents($filename, $image);

if (!file_exists($filename)) {
    echo json_encode(['success' => false, 'message' => 'Failed to save the image.']);
    exit;
}

echo json_encode([
    'success' => true,
    'message' => 'Image received by PHP backend and saved successfully.',
    'path' => 'uploads/' . basename($filename),
]);
