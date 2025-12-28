"""Screen capture component for NiceGUI.

A self-contained component for capturing and displaying screen content.
Designed to be reusable and independent of nice-insights internals.
"""

from __future__ import annotations

from typing import Any, Callable

from nicegui.element import Element


class ScreenCapture(Element, component='screen_capture.js'):
    """Screen capture component for capturing and displaying browser tab content.

    This component uses the Screen Capture API (getDisplayMedia) to capture
    another browser tab and display it as an image. It handles:
    - Aspect ratio preservation while fitting the container
    - Click event forwarding with coordinate transformation
    - Automatic container resizing

    Example:
        capture = ScreenCapture(
            on_click=lambda x, y, w, h: print(f'Clicked at ({x}, {y})'),
            on_capture_started=lambda: print('Capture started'),
        )

        # Later: set image from external source
        capture.set_image('data:image/jpeg;base64,...', width=1920, height=1080)

    Attributes:
        setup_prompt_text: Text shown before capture is set up
        setup_button_text: Text for the setup button
    """

    def __init__(
        self,
        *,
        setup_prompt_text: str = 'Screen Capture Required',
        setup_button_text: str = 'Setup Screen Capture',
        on_click: Callable[[int, int, int, int], Any] | None = None,
        on_right_click: Callable[[int, int, int, int], Any] | None = None,
        on_scroll: Callable[[int, int, int, int, float, float], Any] | None = None,
        on_capture_started: Callable[[], Any] | None = None,
        on_capture_stopped: Callable[[], Any] | None = None,
        on_capture_error: Callable[[str], Any] | None = None,
        on_frame_captured: Callable[[int, int], Any] | None = None,
    ) -> None:
        """Initialize the screen capture component.

        Args:
            setup_prompt_text: Text shown when capture is not set up
            setup_button_text: Text for the setup capture button
            on_click: Callback when image is clicked (image_x, image_y, width, height)
            on_right_click: Callback when image is right-clicked (image_x, image_y, width, height)
            on_scroll: Callback when scrolling on image (image_x, image_y, width, height, delta_x, delta_y)
            on_capture_started: Callback when capture stream starts
            on_capture_stopped: Callback when capture stream stops
            on_capture_error: Callback when capture fails (error message)
            on_frame_captured: Callback when frame is captured (width, height)
        """
        super().__init__()

        self._props['setupPromptText'] = setup_prompt_text
        self._props['setupButtonText'] = setup_button_text

        # Store callbacks
        self._on_click = on_click
        self._on_right_click = on_right_click
        self._on_scroll = on_scroll
        self._on_capture_started = on_capture_started
        self._on_capture_stopped = on_capture_stopped
        self._on_capture_error = on_capture_error
        self._on_frame_captured = on_frame_captured

        # Register event handlers
        self.on('image-click', self._handle_click)
        self.on('image-right-click', self._handle_right_click)
        self.on('image-scroll', self._handle_scroll)
        self.on('capture-started', self._handle_capture_started)
        self.on('capture-stopped', self._handle_capture_stopped)
        self.on('capture-error', self._handle_capture_error)
        self.on('frame-captured', self._handle_frame_captured)

    def _handle_click(self, e: Any) -> None:
        """Handle click event from JavaScript."""
        if self._on_click:
            args = e.args
            self._on_click(
                args['imageX'],
                args['imageY'],
                args['imageWidth'],
                args['imageHeight'],
            )

    def _handle_right_click(self, e: Any) -> None:
        """Handle right-click event from JavaScript."""
        if self._on_right_click:
            args = e.args
            self._on_right_click(
                args['imageX'],
                args['imageY'],
                args['imageWidth'],
                args['imageHeight'],
            )

    def _handle_scroll(self, e: Any) -> None:
        """Handle scroll event from JavaScript."""
        if self._on_scroll:
            args = e.args
            self._on_scroll(
                args['imageX'],
                args['imageY'],
                args['imageWidth'],
                args['imageHeight'],
                args['deltaX'],
                args['deltaY'],
            )

    def _handle_capture_started(self, _e: Any) -> None:
        """Handle capture started event."""
        if self._on_capture_started:
            self._on_capture_started()

    def _handle_capture_stopped(self, _e: Any) -> None:
        """Handle capture stopped event."""
        if self._on_capture_stopped:
            self._on_capture_stopped()

    def _handle_capture_error(self, e: Any) -> None:
        """Handle capture error event."""
        if self._on_capture_error:
            error = e.args.get('error', 'Unknown error')
            self._on_capture_error(error)

    def _handle_frame_captured(self, e: Any) -> None:
        """Handle frame captured event."""
        if self._on_frame_captured:
            args = e.args
            self._on_frame_captured(args['width'], args['height'])

    async def setup_capture(self) -> dict:
        """Setup screen capture by requesting user permission.

        Returns:
            dict with 'success' boolean and optional 'error' message
        """
        return await self.run_method('setupCapture')

    async def capture_frame(self) -> dict:
        """Capture a single frame from the active stream.

        Returns:
            dict with 'success', 'data' (base64 image), 'width', 'height'
        """
        return await self.run_method('captureFrame')

    def stop_capture(self) -> None:
        """Stop the screen capture stream."""
        self.run_method('stopCapture')

    def set_image(
        self,
        data_url: str,
        width: int | None = None,
        height: int | None = None,
    ) -> None:
        """Set the displayed image from an external source.

        Args:
            data_url: Base64 data URL of the image
            width: Optional width of the original image
            height: Optional height of the original image
        """
        self.run_method('setImage', data_url, width, height)

    async def get_state(self) -> dict:
        """Get the current component state.

        Returns:
            dict with captureActive, hasImage, imageWidth, imageHeight
        """
        return await self.run_method('getState')
