<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>PHP Face Backend Sample</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 720px; margin: 32px auto; padding: 0 16px; }
        video, canvas { width: 100%; border-radius: 12px; margin-bottom: 12px; }
        button { padding: 10px 16px; border: none; background: #0166cc; color: white; border-radius: 8px; cursor: pointer; }
        #status { margin-top: 12px; }
    </style>
</head>
<body>
    <h1>PHP Webcam Upload Sample</h1>
    <p>This sample captures webcam frames and submits them to a PHP backend.</p>
    <video id="video" autoplay playsinline></video>
    <canvas id="canvas" width="640" height="480" style="display:none"></canvas>
    <button id="captureButton">Capture Photo</button>
    <div id="status"></div>

    <script>
        const video = document.getElementById('video');
        const canvas = document.getElementById('canvas');
        const status = document.getElementById('status');
        const button = document.getElementById('captureButton');

        function showStatus(message, isError = false) {
            status.textContent = message;
            status.style.color = isError ? '#b00020' : '#006600';
        }

        async function initCamera() {
            try {
                const stream = await navigator.mediaDevices.getUserMedia({ video: true });
                video.srcObject = stream;
            } catch (err) {
                showStatus('Cannot access webcam: ' + err.message, true);
            }
        }

        function captureImage() {
            const context = canvas.getContext('2d');
            context.drawImage(video, 0, 0, canvas.width, canvas.height);
            return canvas.toDataURL('image/jpeg');
        }

        async function sendPhoto() {
            const imageData = captureImage();
            const formData = new FormData();
            formData.append('image', imageData);
            formData.append('name', 'php_user');

            showStatus('Sending photo to PHP backend...', false);
            button.disabled = true;

            try {
                const res = await fetch('process.php', {
                    method: 'POST',
                    body: formData,
                });
                const data = await res.json();
                showStatus(data.message, !data.success);
            } catch (err) {
                showStatus('Error: ' + err.message, true);
            } finally {
                button.disabled = false;
            }
        }

        button.addEventListener('click', sendPhoto);
        initCamera();
    </script>
</body>
</html>
