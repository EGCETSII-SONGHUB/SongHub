function test_zenodo_connection() {
    var xhr = new XMLHttpRequest();
    xhr.open('GET', '/zenodo/status', true);
    xhr.setRequestHeader('Content-Type', 'application/json');
    xhr.onreadystatechange = function () {
        if (xhr.readyState === 4) {
            var banner = document.getElementById("test_zenodo_connection_error");
            if (xhr.status === 200) {
                var response = JSON.parse(xhr.responseText);
                if (!response.success && banner) {
                    banner.style.display = "block";
                }
            } else {
                console.error('Error:', xhr.status);
                if (banner) {
                    banner.style.display = "block";
                }
            }
        }
    };
    xhr.send();
}
