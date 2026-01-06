/**
 * WebRTC service for peer-to-peer media connections.
 * Handles RTCPeerConnection, media streams, and ICE negotiation.
 */

import { DEFAULT_RTC_CONFIG, API_ENDPOINTS, TIMEOUTS } from '../utils/constants';

class WebRTCService {
    constructor(options = {}) {
        this.options = options;
        this.peerConnection = null;
        this.localStream = null;
        this.remoteStream = null;
        this.rtcConfig = DEFAULT_RTC_CONFIG;
        this.iceCandidates = [];
        this.isNegotiating = false;

        // Event callbacks
        this.onLocalStream = null;
        this.onRemoteStream = null;
        this.onIceCandidate = null;
        this.onConnectionStateChange = null;
        this.onError = null;
    }

    /**
     * Initialize WebRTC configuration from server.
     */
    async initialize() {
        try {
            const response = await fetch(API_ENDPOINTS.WEBRTC_CONFIG);
            if (response.ok) {
                this.rtcConfig = await response.json();
            }
        } catch (error) {
            console.warn('Failed to fetch WebRTC config, using defaults:', error);
        }
    }

    /**
     * Get local media stream.
     */
    async getLocalStream(constraints) {
        try {
            this.localStream = await navigator.mediaDevices.getUserMedia(constraints);

            if (this.onLocalStream) {
                this.onLocalStream(this.localStream);
            }

            return this.localStream;
        } catch (error) {
            console.error('Failed to get local stream:', error);
            if (this.onError) {
                this.onError('media_access_denied', error);
            }
            throw error;
        }
    }

    /**
     * Create RTCPeerConnection.
     */
    createPeerConnection() {
        if (this.peerConnection) {
            this.closePeerConnection();
        }

        this.peerConnection = new RTCPeerConnection(this.rtcConfig);
        this.remoteStream = new MediaStream();

        // Add local tracks to connection
        if (this.localStream) {
            this.localStream.getTracks().forEach(track => {
                this.peerConnection.addTrack(track, this.localStream);
            });
        }

        // Handle remote tracks
        this.peerConnection.ontrack = (event) => {
            event.streams[0].getTracks().forEach(track => {
                this.remoteStream.addTrack(track);
            });

            if (this.onRemoteStream) {
                this.onRemoteStream(this.remoteStream);
            }
        };

        // Handle ICE candidates
        this.peerConnection.onicecandidate = (event) => {
            if (event.candidate && this.onIceCandidate) {
                this.onIceCandidate({
                    candidate: event.candidate.candidate,
                    sdpMid: event.candidate.sdpMid,
                    sdpMLineIndex: event.candidate.sdpMLineIndex,
                });
            }
        };

        // Handle connection state changes
        this.peerConnection.onconnectionstatechange = () => {
            const state = this.peerConnection.connectionState;

            if (this.onConnectionStateChange) {
                this.onConnectionStateChange(state);
            }

            if (state === 'failed') {
                if (this.onError) {
                    this.onError('connection_failed');
                }
            }
        };

        // Handle ICE connection state
        this.peerConnection.oniceconnectionstatechange = () => {
            const state = this.peerConnection.iceConnectionState;
            console.log('ICE connection state:', state);

            if (state === 'disconnected' || state === 'failed') {
                if (this.onConnectionStateChange) {
                    this.onConnectionStateChange(state);
                }
            }
        };

        // Handle negotiation needed
        this.peerConnection.onnegotiationneeded = async () => {
            // Prevent multiple simultaneous negotiations
            if (this.isNegotiating) return;
            this.isNegotiating = true;
        };

        return this.peerConnection;
    }

    /**
     * Create and return SDP offer.
     */
    async createOffer() {
        if (!this.peerConnection) {
            throw new Error('Peer connection not initialized');
        }

        try {
            const offer = await this.peerConnection.createOffer({
                offerToReceiveAudio: true,
                offerToReceiveVideo: this.options.mode === 'video',
            });

            await this.peerConnection.setLocalDescription(offer);

            return {
                type: 'offer',
                sdp: offer.sdp,
            };
        } catch (error) {
            console.error('Failed to create offer:', error);
            throw error;
        }
    }

    /**
     * Handle incoming SDP offer and create answer.
     */
    async handleOffer(sdp) {
        if (!this.peerConnection) {
            this.createPeerConnection();
        }

        try {
            const offer = new RTCSessionDescription({ type: 'offer', sdp });
            await this.peerConnection.setRemoteDescription(offer);

            // Add any buffered ICE candidates
            await this.processPendingCandidates();

            const answer = await this.peerConnection.createAnswer();
            await this.peerConnection.setLocalDescription(answer);

            return {
                type: 'answer',
                sdp: answer.sdp,
            };
        } catch (error) {
            console.error('Failed to handle offer:', error);
            throw error;
        }
    }

    /**
     * Handle incoming SDP answer.
     */
    async handleAnswer(sdp) {
        if (!this.peerConnection) {
            throw new Error('Peer connection not initialized');
        }

        try {
            const answer = new RTCSessionDescription({ type: 'answer', sdp });
            await this.peerConnection.setRemoteDescription(answer);

            // Add any buffered ICE candidates
            await this.processPendingCandidates();

            this.isNegotiating = false;
        } catch (error) {
            console.error('Failed to handle answer:', error);
            throw error;
        }
    }

    /**
     * Add ICE candidate.
     */
    async addIceCandidate(candidate) {
        if (!candidate || !candidate.candidate) return;

        const iceCandidate = new RTCIceCandidate({
            candidate: candidate.candidate,
            sdpMid: candidate.sdpMid,
            sdpMLineIndex: candidate.sdpMLineIndex,
        });

        // Buffer candidates if remote description not set yet
        if (!this.peerConnection?.remoteDescription) {
            this.iceCandidates.push(iceCandidate);
            return;
        }

        try {
            await this.peerConnection.addIceCandidate(iceCandidate);
        } catch (error) {
            console.error('Failed to add ICE candidate:', error);
        }
    }

    /**
     * Process pending ICE candidates.
     */
    async processPendingCandidates() {
        while (this.iceCandidates.length > 0) {
            const candidate = this.iceCandidates.shift();
            try {
                await this.peerConnection.addIceCandidate(candidate);
            } catch (error) {
                console.error('Failed to add pending ICE candidate:', error);
            }
        }
    }

    /**
     * Toggle audio track.
     */
    toggleAudio(enabled) {
        if (this.localStream) {
            this.localStream.getAudioTracks().forEach(track => {
                track.enabled = enabled;
            });
        }
        return enabled;
    }

    /**
     * Toggle video track.
     */
    toggleVideo(enabled) {
        if (this.localStream) {
            this.localStream.getVideoTracks().forEach(track => {
                track.enabled = enabled;
            });
        }
        return enabled;
    }

    /**
     * Get audio enabled state.
     */
    isAudioEnabled() {
        if (!this.localStream) return false;
        const audioTrack = this.localStream.getAudioTracks()[0];
        return audioTrack?.enabled ?? false;
    }

    /**
     * Get video enabled state.
     */
    isVideoEnabled() {
        if (!this.localStream) return false;
        const videoTrack = this.localStream.getVideoTracks()[0];
        return videoTrack?.enabled ?? false;
    }

    /**
     * Replace video track (for camera switch).
     */
    async replaceVideoTrack(newStream) {
        const videoTrack = newStream.getVideoTracks()[0];
        if (!videoTrack) return;

        const sender = this.peerConnection?.getSenders().find(
            s => s.track?.kind === 'video'
        );

        if (sender) {
            await sender.replaceTrack(videoTrack);
        }

        // Update local stream
        if (this.localStream) {
            const oldTrack = this.localStream.getVideoTracks()[0];
            if (oldTrack) {
                this.localStream.removeTrack(oldTrack);
                oldTrack.stop();
            }
            this.localStream.addTrack(videoTrack);
        }
    }

    /**
     * Get connection stats.
     */
    async getStats() {
        if (!this.peerConnection) return null;

        try {
            const stats = await this.peerConnection.getStats();
            const report = {};

            stats.forEach(stat => {
                if (stat.type === 'inbound-rtp' || stat.type === 'outbound-rtp') {
                    report[stat.type] = stat;
                }
            });

            return report;
        } catch (error) {
            console.error('Failed to get stats:', error);
            return null;
        }
    }

    /**
     * Close peer connection.
     */
    closePeerConnection() {
        if (this.peerConnection) {
            this.peerConnection.close();
            this.peerConnection = null;
        }

        this.remoteStream = null;
        this.iceCandidates = [];
        this.isNegotiating = false;
    }

    /**
     * Stop local stream and close everything.
     */
    disconnect() {
        // Stop all local tracks
        if (this.localStream) {
            this.localStream.getTracks().forEach(track => track.stop());
            this.localStream = null;
        }

        this.closePeerConnection();
    }

    /**
     * Get current connection state.
     */
    getConnectionState() {
        return this.peerConnection?.connectionState || 'closed';
    }
}

export default WebRTCService;
